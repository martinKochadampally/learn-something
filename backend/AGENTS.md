# Backend coding conventions

- Put all Python imports at the top of the module after its docstring. Group them in this order — standard library, third-party packages, then local project imports. Separate groups with a blank line. Within each group, alphabetize by module name and alphabetize names imported from the same module. Apply this to tests as well.
- Define environment settings in `src/backend/settings.py` using Pydantic `BaseSettings` from `pydantic-settings`. Load local credentials from the Git-ignored `.env`, allow environment variables to override them, and use `SecretStr` for secrets. Store per-wiki preferences in `wiki.toml`.
- Consult the [Refactoring Guru design patterns catalog](https://refactoring.guru/design-patterns) when choosing a pattern. Use a pattern when it solves a concrete design problem, such as an Adapter for a provider whose interface differs from the one the application expects. Prefer a simple function when it already meets the requirement.
