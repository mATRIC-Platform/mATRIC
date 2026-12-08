# Contributing to mATRIC

Thank you for your interest in contributing to mATRIC. Contributions are welcome from researchers, developers, students and collaborators in academia and industry alike, and they take many forms: bug reports, documentation improvements, feature suggestions, tests, and code.

mATRIC is the Multi Access Technology Intelligent Controller, developed at the [Smart Internet Lab, University of Bristol](https://www.bristol.ac.uk/engineering/research/smart/). It is an open source controller for all wired and wireless access points, including but not limited to 5G, WiFi and LiFi, providing intelligent control and optimisation across them.

By taking part in this project you agree to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Ways to contribute

- Reporting bugs
- Suggesting new features or improvements
- Improving the documentation
- Submitting bug fixes
- Adding tests
- Improving existing functionality
- Supporting a new access point by extending the base agent
- Writing an xApp that uses the platform

Before starting a significant change, open an issue to discuss it with the maintainers. That avoids effort on something that duplicates work in progress or does not fit the direction of the project.

## Reporting issues

Before creating a new issue, check whether a similar one already exists, make sure you are using a supported version of the project, and gather enough information for the issue to be reproduced.

Where applicable, include:

- The version or commit you are using
- Your operating system and environment
- The steps to reproduce the problem
- What you expected to happen
- What happened instead
- Relevant logs or error messages

For anything involving the stack, the output of `docker compose ps` and the logs of the service concerned are usually the fastest route to a diagnosis.

Do not include passwords, API keys, credentials, personal information or other sensitive data in an issue.

Security vulnerabilities must not be reported through public GitHub issues. Follow the instructions in [SECURITY.md](SECURITY.md) instead.

## Development setup

Fork the repository, then clone your fork and create a branch for your work:

```bash
git clone https://github.com/your-username/mATRIC.git
cd mATRIC
git checkout -b feature/your-change
```

Before starting the stack, configure `.env`. Generate secrets rather than inventing them:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

At a minimum, set your own `JWT_SECRET_KEY`, `POSTGRES_PASSWORD` and `RABBITMQ_PASSWORD`. Never reuse a value from a deployment on a development machine, or the reverse.

Then start the stack:

```bash
docker compose up -d --build
```

The [local development guide](docs/get-started/run-locally.md) covers the full setup, including creating the first administrator, generating the InfluxDB token, and the failures worth knowing about. The [configuration reference](docs/get-started/configuration.md) documents every environment variable.

Keep each pull request focused on a single change where possible.

## Coding guidelines

Contributions should follow the existing coding style and project structure, be clear and maintainable, include comments where behaviour is not obvious from the code, avoid unrelated formatting or refactoring changes, and update the documentation when behaviour or public interfaces change.

**Backend.** Follow [PEP 8](https://peps.python.org/pep-0008/), use type hints, and define request and response shapes as Pydantic models rather than loose dictionaries. New endpoints belong in a router under `app/routes` and should state their authentication requirements explicitly.

**Frontend.** Follow the linting configuration in the repository, write TypeScript rather than untyped JavaScript, and build interfaces from the existing Chakra UI components so that new screens match the ones already there.

**Documentation.** A change that alters behaviour should update the page that describes that behaviour. Documentation lives in `docs/` as Markdown, in British English, without hyphenated phrases in prose.

**Generated files.** The OpenAPI document at `openapi.json` is exported from the running backend. If your change alters the API, export it again and commit it with your change, so the published reference stays accurate.

Where automated formatting, linting or static analysis tools are configured in the repository, contributions should pass those checks before submission.

## Testing

The backend suite lives in `backend/tests` and the frontend suite in `frontend/__tests__`. Both run in continuous integration on every push and pull request, and both enforce a minimum coverage.

Before opening a pull request, run the relevant suite and check that existing tests still pass, that new functionality has tests, and that a bug fix includes a test that would have caught the bug.

```bash
# backend, inside the running container
docker compose exec backend bash -c "cd /app && python -m pytest tests/ -q"

# frontend
cd frontend && npm test
```

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org):

```
<type>(<scope>): <description>
```

Valid types are `feat`, `fix`, `docs`, `test`, `chore` and `refactor`. For example:

```
fix(api): correct access point metrics synchronisation
feat(controller): add support for LiFi integration
docs: update the deployment guide
```

Avoid messages such as `fix`, `update` or `changes` that say nothing about what was done.

## Pull requests

Push your branch and open a pull request against `master`:

```bash
git push origin feature/your-change
```

A useful pull request has a clear title, explains what the change does and why it is needed, references any related issue, describes how the change was tested, includes screenshots for visual changes, and states plainly whether anything about existing behaviour has changed.

A maintainer will review it and either merge it or come back with suggestions. Submitting a pull request does not guarantee that it will be merged.

## Research contributions

If your contribution comes out of research or academic work, cite the paper or preprint where relevant, share anonymised datasets or benchmarking scripts where you can, and place research modules and prototypes under `contrib/your-name/` rather than in the main tree.

If mATRIC supports a publication, please cite it. Citation metadata is in [CITATION.cff](CITATION.cff).

## Licensing

By contributing to this project, you agree that your contributions are released under the same licence as the project, the [BSD 3 Clause Licence](LICENSE), unless otherwise stated.

## Questions

If you are unsure whether a proposed contribution is appropriate, open a GitHub issue or discussion before beginning substantial work, or write to info@matric.uk.