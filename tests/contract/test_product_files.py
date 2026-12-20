"""`adapters/product_files`: the product's own data, read at each call and never written: `name`, `maintainer` and
`repository` of `product.json`, `version` and `license` of `pyproject.toml`'s `[project]`. A file missing or
unreadable, a field missing or not text: `ProductFileError` naming the file and the field, never a value.
The repository's own two files, read here with the check's own `json` and `tomllib`; made-up files in `tmp_path`.
"""
import json                                                                  # the check's own read of product.json
import tomllib                                                               # the check's own read of pyproject.toml
from pathlib import Path                                                     # files

import pytest                                                                # raises, a table of cases

from ade.adapters.product_files import ROOT, ProductData, ProductFileError, ProductFiles  # under test

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PRODUCT = {"name": "Made-up App", "slug": "made-up", "maintainer": "Made-up Name <made-up@example.org>",
           "repository": "https://example.org/made-up/app"}                  # a product.json of made-up values
PYPROJECT = '[project]\nname = "made-up"\nversion = "9.8.7"\nlicense = "Made-up-1.0"\n'  # its pyproject.toml


def folder(tmp_path: Path, product: "dict | str | None" = PRODUCT, pyproject: "str | None" = PYPROJECT) -> Path:
    """A made-up root with the two files as given (None: left out; a string for product.json: written as is)."""
    if product is not None:                                                  # product.json
        text = product if isinstance(product, str) else json.dumps(product)  # as given
        (tmp_path / "product.json").write_text(text, encoding="utf-8")
    if pyproject is not None:                                                # pyproject.toml
        (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    return tmp_path                                                          # the root


def test_the_repositorys_own_files():
    """The default root is the repository's (the folder `ade` lies in); its two files read as they stand."""
    # Catches: a version or a licence written into the app instead of read from the files that hold them.
    assert ROOT == REPO                                                      # from source: the repository's root
    product = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # the check's own reads
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert ProductFiles().read() == ProductData(name="HAIDES", maintainer=product["maintainer"],
                                                repository=product["repository"], version=project["version"],
                                                licence="AGPL-3.0-only")    # as written there
    assert project["license"] == "AGPL-3.0-only"                             # the licence stated once


def test_made_up_files_are_read_at_each_call(tmp_path):
    """A made-up root; a file changed between two calls is read again."""
    # Catches: values cached from the first read (About would show a version the files no longer hold).
    files = ProductFiles(folder(tmp_path))                                   # the made-up root
    assert files.read() == ProductData("Made-up App", "Made-up Name <made-up@example.org>",
                                       "https://example.org/made-up/app", "9.8.7", "Made-up-1.0")
    (tmp_path / "pyproject.toml").write_text(PYPROJECT.replace("9.8.7", "9.8.8"), encoding="utf-8")
    assert files.read().version == "9.8.8"                                   # read again


@pytest.mark.parametrize("left_out", ["product.json", "pyproject.toml"])
def test_a_missing_file_is_named(tmp_path, left_out):
    """Either file missing: refused, the file named."""
    # Catches: About drawing nothing, or a made-up default, where a file is not beside the package.
    root = folder(tmp_path, None if left_out == "product.json" else PRODUCT,
                  None if left_out == "pyproject.toml" else PYPROJECT)       # one file left out
    with pytest.raises(ProductFileError) as caught:                          # refused
        ProductFiles(root).read()
    assert str(caught.value).startswith(f"{left_out}: ") and isinstance(caught.value, ValueError)


@pytest.mark.parametrize("bad", ["{not json", "[1, 2]"])
def test_an_unreadable_product_file_is_named(tmp_path, bad):
    """A product.json that is not JSON, or not an object: refused, the file named."""
    # Catches: a parser's exception escaping as a bug instead of a refusal said in the panel.
    with pytest.raises(ProductFileError) as caught:                          # refused
        ProductFiles(folder(tmp_path, bad)).read()
    assert str(caught.value).startswith("product.json: ")


@pytest.mark.parametrize("field", ["name", "maintainer", "repository"])
def test_a_product_field_missing_or_not_text_is_named_without_its_value(tmp_path, field):
    """Each field of product.json missing, then holding a number: refused, the field named, no value said."""
    # Catches: a field silently taken as empty, or a value echoed in the message (it is drawn in the window).
    with pytest.raises(ProductFileError) as missing:                         # left out
        ProductFiles(folder(tmp_path, {k: v for k, v in PRODUCT.items() if k != field})).read()
    assert str(missing.value) == f"product.json: the field {field} is missing"
    with pytest.raises(ProductFileError) as number:                          # not text
        ProductFiles(folder(tmp_path, {**PRODUCT, field: 31337})).read()
    assert str(number.value) == f"product.json: the field {field} is not text" and "31337" not in str(number.value)


@pytest.mark.parametrize("field", ["version", "license"])
def test_a_project_field_missing_or_not_text_is_named_without_its_value(tmp_path, field):
    """`[project] version` or `license` missing, then a table: refused, the field named, no value said."""
    # Catches: a version or a licence made up when the file lacks it, or the table's content echoed.
    lines = [line for line in PYPROJECT.splitlines() if not line.startswith(field)]  # the field left out
    with pytest.raises(ProductFileError) as missing:                         # left out
        ProductFiles(folder(tmp_path, pyproject="\n".join(lines) + "\n")).read()
    assert str(missing.value) == f"pyproject.toml: [project] {field} is missing"
    with pytest.raises(ProductFileError) as table:                           # not text
        ProductFiles(folder(tmp_path, pyproject="\n".join(lines) + f'\n{field} = {{ text = "made-up-secret" }}\n')).read()
    assert str(table.value) == f"pyproject.toml: [project] {field} is not text"
    assert "made-up-secret" not in str(table.value)


def test_an_unreadable_pyproject_is_named(tmp_path):
    """A pyproject.toml that is not TOML: refused, the file named."""
    # Catches: a parser's exception escaping as a bug instead of a refusal said in the panel.
    with pytest.raises(ProductFileError) as caught:                          # refused
        ProductFiles(folder(tmp_path, pyproject="[project\nversion = ")).read()
    assert str(caught.value).startswith("pyproject.toml: ")
