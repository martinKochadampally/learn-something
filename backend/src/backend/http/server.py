"""Serve the local browser app and adapt HTTP requests to study operations."""

import argparse
from contextlib import redirect_stdout
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import parse_qs, quote, unquote, urlsplit

from pydantic import ValidationError

from ..application.dispatcher import OperationDispatcher
from ..settings import Settings


_MAX_JSON = 1024 * 1024
_MAX_UPLOAD = 64 * 1024 * 1024
_SOURCE_TYPES = {
    ".pdf": "application/pdf",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


class RequestError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class BrowserHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, operations, lock, directory, **kwargs):
        self.operations = operations
        self.lock = lock
        super().__init__(*args, directory=directory, **kwargs)

    def setup(self):
        super().setup()
        self.connection.settimeout(60)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "same-origin")
        if self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _local(self, *, require_origin=False):
        host = self.headers.get("Host", "")
        if host.partition(":")[0] not in {"127.0.0.1", "localhost"}:
            raise RequestError(HTTPStatus.FORBIDDEN, "Open the app using its loopback address.")
        if self.headers.get("Sec-Fetch-Site") not in {None, "same-origin", "none"}:
            raise RequestError(HTTPStatus.FORBIDDEN, "Open this resource from the study app.")
        if require_origin and self.headers.get("Origin") != f"http://{host}":
            raise RequestError(HTTPStatus.FORBIDDEN, "Make this request from the study app.")

    def _json(self, payload, status=HTTPStatus.OK):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _error(self, error):
        self._json({"error": {"message": str(error)}}, error.status)

    def _length(self, limit):
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            size = 0
        if size < 1 or self.headers.get("Transfer-Encoding"):
            raise RequestError(HTTPStatus.BAD_REQUEST, "A request body is required.")
        if size > limit:
            raise RequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The request exceeds the size limit.")
        return size

    def _run(self, request):
        with self.lock:
            return self.operations.request(request)

    def _upload(self, query):
        args = parse_qs(query)
        course_id = args.get("course_id", [None])[0]
        name = unquote(self.headers.get("X-File-Name", ""))
        if (not name or len(name.encode()) > 255 or "/" in name or "\\" in name
                or any(ord(char) < 32 for char in name) or Path(name).suffix.lower() not in _SOURCE_TYPES):
            raise RequestError(HTTPStatus.BAD_REQUEST, "Choose a PDF or PowerPoint (.pptx) file.")
        size = self._length(_MAX_UPLOAD)
        with TemporaryDirectory(prefix="study-upload-") as directory:
            path = Path(directory) / name
            with path.open("wb") as stream:
                while size:
                    chunk = self.rfile.read(min(size, 65536))
                    if not chunk:
                        raise RequestError(HTTPStatus.BAD_REQUEST, "The upload was interrupted.")
                    stream.write(chunk)
                    size -= len(chunk)
            params = {"path": str(path)}
            operation = "course.preview"
            if course_id is not None:
                params["course_id"] = course_id
                operation = "upload.preview"
            return self._run({"id": "upload", "op": operation, "params": params})

    def do_POST(self):
        try:
            self._local(require_origin=True)
            target = urlsplit(self.path)
            if target.path == "/api/upload":
                result = self._upload(target.query)
            elif target.path == "/api/operation":
                if self.headers.get_content_type() != "application/json":
                    raise RequestError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send a JSON operation.")
                length = self._length(_MAX_JSON)
                try:
                    request = json.loads(self.rfile.read(length))
                except (ValueError, RecursionError) as exc:
                    raise RequestError(HTTPStatus.BAD_REQUEST, "Send a valid JSON operation.") from exc
                if isinstance(request, dict) and request.get("op") in ("course.preview", "upload.preview"):
                    raise RequestError(HTTPStatus.BAD_REQUEST, "Use the file picker to preview an import.")
                result = self._run(request)
            else:
                raise RequestError(HTTPStatus.NOT_FOUND, "Unknown endpoint.")
            self._json(result)
        except RequestError as error:
            self._error(error)
        except OSError:
            self.close_connection = True

    def _source(self, query):
        args = parse_qs(query)
        params = {key: args.get(key, [""])[0] for key in ("course_id", "path")}
        reply = self._run({"id": "source", "op": "library.read", "params": params})
        if "absolute_path" not in reply.get("result", {}):
            raise RequestError(HTTPStatus.NOT_FOUND, "The archived source is unavailable.")
        path = Path(reply["result"]["absolute_path"])
        media_type = _SOURCE_TYPES.get(path.suffix.lower())
        if media_type is None:
            raise RequestError(HTTPStatus.NOT_FOUND, "The archived source type is unsupported.")
        try:
            stream = path.open("rb")
        except OSError as exc:
            raise RequestError(HTTPStatus.NOT_FOUND, "The archived source is unavailable.") from exc
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(os.fstat(stream.fileno()).st_size))
        disposition = "inline" if path.suffix.lower() == ".pdf" else "attachment"
        name = reply["result"]["filename"]
        self.send_header("Content-Disposition", f"{disposition}; filename*=UTF-8''{quote(name)}")
        self.end_headers()
        return stream

    def send_head(self):
        try:
            self._local()
            target = urlsplit(self.path)
            if target.path == "/api/source":
                return self._source(target.query)
            if target.path in {"/", "/index.html"}:
                self.path = "/index.html"
            elif not target.path.startswith("/assets/"):
                raise RequestError(HTTPStatus.NOT_FOUND, "Page not found.")
            else:
                relative = self.directory_path / unquote(target.path).lstrip("/")
                if not relative.resolve().is_relative_to(self.directory_path / "assets") or not relative.is_file():
                    raise RequestError(HTTPStatus.NOT_FOUND, "Asset not found.")
            return super().send_head()
        except RequestError as error:
            self.send_error(error.status, str(error))
            return None

    @property
    def directory_path(self):
        return Path(self.directory).resolve()

    def log_request(self, code="-", size="-"):
        # The source URL contains a course identifier and archive path.
        pass


class BrowserServer(ThreadingHTTPServer):
    daemon_threads = False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the local Learn Something browser app.")
    parser.add_argument("--library", type=Path, help="course library directory")
    parser.add_argument("--port", type=int, default=8765, help="loopback port (default: 8765)")
    parser.add_argument("--static", type=Path, required=True, help="Vite build directory")
    args = parser.parse_args(argv)
    try:
        operations = OperationDispatcher(Settings(), args.library)
    except ValidationError as error:
        fields = ", ".join(sorted({str(item["loc"][0]).upper() for item in error.errors(include_input=False)}))
        print(f"Check the backend configuration for {fields}.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"Cannot open the course library. {error}", file=sys.stderr)
        return 1
    try:
        handler = partial(BrowserHandler, operations=operations, lock=Lock(), directory=str(args.static))
        with BrowserServer(("127.0.0.1", args.port), handler) as server:
            print(f"Learn Something is listening at http://127.0.0.1:{server.server_port}", flush=True)
            with redirect_stdout(sys.stderr):
                server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, OverflowError) as error:
        print(f"Cannot run the local web server. {error}", file=sys.stderr)
        return 1
    finally:
        operations.close()
    return 0
