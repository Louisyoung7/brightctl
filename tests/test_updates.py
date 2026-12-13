import pytest

from brightctl.services.updates import is_newer, parse_atom_feed, parse_version

ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en-US">
  <id>tag:github.com,2008:/Louisyoung7/brightctl/releases</id>
  <title>Release notes from brightctl</title>
  <entry>
    <id>tag:github.com,2008:Repository/1/v0.2.0</id>
    <title>v0.2.0</title>
    <link rel="alternate" type="text/html" href="https://github.com/Louisyoung7/brightctl/releases/tag/v0.2.0"/>
    <content type="html">&lt;p&gt;新功能&lt;/p&gt;</content>
  </entry>
  <entry>
    <title>v0.1.0</title>
    <link rel="alternate" type="text/html" href="https://github.com/Louisyoung7/brightctl/releases/tag/v0.1.0"/>
  </entry>
</feed>
"""


def test_parse_atom_feed_returns_latest_release() -> None:
    release = parse_atom_feed(ATOM.encode("utf-8"))

    assert release is not None
    assert release.version == "0.2.0"
    assert release.title == "v0.2.0"
    assert release.url.endswith("/releases/tag/v0.2.0")


def test_parse_atom_feed_falls_back_to_link_tag() -> None:
    data = (
        '<feed xmlns="http://www.w3.org/2005/Atom"><entry>'
        "<title>nightly</title>"
        '<link rel="alternate" href="https://github.com/o/r/releases/tag/v1.2.3"/>'
        "</entry></feed>"
    ).encode()

    release = parse_atom_feed(data)

    assert release is not None
    assert release.version == "1.2.3"


def test_parse_atom_feed_rejects_invalid_payloads() -> None:
    assert parse_atom_feed(b"not xml") is None
    assert parse_atom_feed(b"<feed xmlns='http://www.w3.org/2005/Atom'/>") is None
    assert parse_atom_feed(b"<feed><entry><title>nightly</title></entry></feed>") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0.1.0", (0, 1, 0)),
        ("v1.2", (1, 2)),
        ("V2.0.0-rc1", (2, 0, 0)),
        ("", None),
        ("v", None),
        ("1.x.0", None),
    ],
)
def test_parse_version(text: str, expected: tuple[int, ...] | None) -> None:
    assert parse_version(text) == expected


@pytest.mark.parametrize(
    ("candidate", "current", "expected"),
    [
        ("0.2.0", "0.1.9", True),
        ("0.10.0", "0.9.9", True),
        ("v0.2", "0.2.0", False),
        ("0.2.1", "0.2", True),
        ("0.2.0", "0.2.0", False),
        ("0.2.0-rc1", "0.1.0", True),
        ("nonsense", "0.1.0", False),
    ],
)
def test_is_newer(candidate: str, current: str, expected: bool) -> None:
    assert is_newer(candidate, current) is expected
