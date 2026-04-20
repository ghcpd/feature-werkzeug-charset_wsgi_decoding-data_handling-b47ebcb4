# Workflow

The environment variable `DEPS_IMAGE` contains the Docker image with all dependencies pre-installed.
**All project code and tests MUST run inside this container:**

```bash
docker run --rm -v "$(pwd):/repo" -w /repo "$DEPS_IMAGE" python3 -m pytest tests/test_routing.py::TestDefaultSubdomain::test_match_args tests/test_routing.py::TestSubdomainMatching::test_match_args tests/test_test.py::test_builder_from_environ tests/test_test.py::test_correct_encoding tests/test_wrappers.py::test_request_repr -xvs
```

Do NOT `pip install` on the host — the container already has everything.
Make sure all tests passed after making changes.
