from unittest import TestCase
from unittest.mock import ANY, Mock

from backend.wiki import compiler, ingestion as service


def passage(pid, text="Quartz scratches glass."):
    return {"id": pid, "location": "slide 1", "text": text}


def concept(pid, evidence, related=()):
    return {"id": pid, "type": "Study Concept", "title": "Quartz",
            "description": "Properties of quartz.", "related": list(related),
            "paragraphs": [{"text": "Quartz scratches glass.", "evidence": [evidence]}]}


class CompilerTest(TestCase):
    def test_two_lectures_add_evidence_to_one_concept(self):
        state = {"pages": {}, "sources": {}}
        for source, ref in [("lecture", "p1"), ("lab", "p2")]:
            invoke = Mock(return_value={"pages": [concept("concept-quartz", ref)]})
            batch = [passage(ref)]
            updates = compiler.compile_source(invoke, source, batch, state["pages"], "rules")
            invoke.assert_called_once_with("compile", ANY, {
                "filename": source, "schema": "rules", "passages": batch, "existing": ANY,
            })
            if source == "lab":
                existing, = invoke.call_args.args[2]["existing"]
                self.assertEqual(existing["id"], "concept-quartz")
                self.assertEqual(existing["paragraphs"], ["Quartz scratches glass."])
            state["sources"][source] = {"locations": {ref: "slide 1"}}
            service._merge(state, updates, source, invoke)
        self.assertEqual(list(state["pages"]), ["concept-quartz"])
        paragraph, = state["pages"]["concept-quartz"]["paragraphs"]
        self.assertEqual(paragraph["evidence"], [
            {"source": "lecture", "id": "p1"}, {"source": "lab", "id": "p2"},
        ])

    def test_empty_batches(self):
        batch = [passage("intro", "a" * 6000), passage("p1", "b" * 6000)]
        page = concept("concept-quartz", "p1")
        for proposals in [[], [page]]:
            with self.subTest(proposals=proposals):
                invoke = Mock(side_effect=[{"pages": []}, {"pages": proposals}])
                self.assertEqual(compiler.compile_source(invoke, "lab", batch, {}, ""), proposals)
                self.assertEqual(invoke.call_count, 2)

    def test_retries_malformed_paragraphs_before_applying_any_proposal(self):
        valid = concept("concept-quartz", "p1")
        malformed = {**valid, "id": "concept-discarded", "paragraphs": ["Uncited text"]}
        invoke = Mock(side_effect=[{"pages": [valid, malformed]}, {"pages": [valid]}])

        self.assertEqual(compiler.compile_source(invoke, "lab", [passage("p1")], {}, ""), [valid])
        first, retry = invoke.call_args_list
        self.assertEqual((first.args[0], retry.args[0]), ("compile", "compile_retry"))
        self.assertIn("pages[1].paragraphs[0]", retry.args[2]["validation_error"])

    def test_links_to_existing_and_new_concepts(self):
        old = concept("concept-existing", "old")
        legacy = {**old, "id": "source-legacy", "type": "Source Summary"}
        pages = {page["id"]: page for page in [old, legacy]}
        first = concept("concept-first", "p1", [old["id"], "concept-second"])
        second = concept("concept-second", "p1", [first["id"]])
        invoke = Mock(return_value={"pages": [first, second]})
        updates = compiler.compile_source(invoke, "lab", [passage("p1")], pages, "")
        self.assertEqual(updates, [first, second])
        self.assertEqual([p["id"] for p in invoke.call_args.args[2]["existing"]], [old["id"]])

    def test_invalid_proposals(self):
        page = concept("concept-quartz", "p1")
        legacy = {**page, "id": "concept-legacy", "type": "Source Summary"}
        pages = {legacy["id"]: legacy}
        for invalid in [
            {**page, "type": "Source Summary"},
            {**page, "id": legacy["id"]},
            {**page, "related": [legacy["id"]]},
            {**page, "related": ["concept-unknown"]},
            concept(page["id"], "unknown-passage"),
        ]:
            with self.subTest(invalid=invalid):
                invoke = Mock(return_value={"pages": [invalid]})
                with self.assertRaises(ValueError):
                    compiler.compile_source(invoke, "lab", [passage("p1")], pages, "")
                self.assertEqual(pages, {legacy["id"]: legacy})

    def test_routing_and_splitting_operations(self):
        first = {"id": "concept-quartz", "title": "Quartz", "description": "Mineral"}
        second = {"id": "concept-granite", "title": "Granite", "description": "Rock"}
        folder = {"id": "wiki/minerals", "title": "Minerals", "description": "Mineral types"}
        groups = {"minerals": [first["id"]], "rocks": [second["id"]]}
        invoke = Mock(side_effect=[{"id": folder["id"]}, {"groups": groups}])
        self.assertEqual(compiler.route(invoke, first, [folder]), folder["id"])
        invoke.assert_called_with("route", ANY, {"page": first, "entries": [folder]})
        self.assertEqual(compiler.split(invoke, [first, second]), groups)
        invoke.assert_called_with("split", ANY, {"pages": [first, second]})
