# Contributing to Hephaistos

[Open an issue](https://github.com/yermukhamed0777/Hephaistos/issues) with the
Metron version, operating system, Python version, command, expected result, and
actual status or error. Attach the smallest shareable case JSON that reproduces
the result. Include its catalog if the case references `catalog_id` and you
can share the data. For a modeling limitation, describe the geometry, support,
load location, and assumption that fails. Remove team or supplier information
you lack permission to share.

Before opening a pull request, run this from the repository root.

```text
python -m unittest discover -s tests -t . -v
```

For changes to mechanics or material evidence, include the independent
calculation or source locator that supports the expected result. Label
synthetic fixtures explicitly.
