#!/usr/bin/env python3
"""Append LaTeX body pages to the untouched JSPS template PDF.

The output is an incremental PDF update: every byte of the template remains
an exact prefix of the result.  The seven form pages retain their original
objects; draft-only overflow pages from the LaTeX body may be appended after
them so clipped material remains visible while the application is edited.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import Iterable

try:
    import pypdf
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import (
        ArrayObject,
        DecodedStreamObject,
        DictionaryObject,
        FloatObject,
        NameObject,
        NumberObject,
        RectangleObject,
    )
except ImportError as exc:  # pragma: no cover - exercised by users without deps
    raise SystemExit(
        "pypdf is required. Install the pinned dependency with "
        "`python3 -m pip install -r requirements.txt`."
    ) from exc


PINNED_PYPDF_VERSION = "6.14.2"
PAGE_WIDTH = 595.32
PAGE_HEIGHT = 841.92
PAGE_COUNT = 7

# (left, bottom, right, top), in PDF points.  Pages 1, 3, 5, and 7 are 1 bp
# below the exact lower border of their protected instruction boxes; the
# continuation pages are 8 bp below.  Although page 1's instruction box is
# wider, every page uses the narrower standard measure from pages 2--7.
#
# LaTeX lays out text down to y=56.70 bp, but glyphs on the final baseline can
# extend below that logical boundary.  Let the PDF clip continue 5 bp lower so
# descenders are preserved without changing line breaks or page allocation.
BODY_CLIPS = (
    (51.00, 51.70, 544.20, 633.68),
    (51.00, 51.70, 544.20, 761.44),
    (51.00, 51.70, 544.20, 741.68),
    (51.00, 51.70, 544.20, 761.44),
    (51.00, 51.70, 544.20, 647.36),
    (51.00, 51.70, 544.20, 761.44),
    (51.00, 51.70, 544.20, 631.52),
)


class CompositionError(RuntimeError):
    """Raised when an invariant needed for lossless composition is violated."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _expected_hash(hash_file: Path) -> str:
    value = hash_file.read_text(encoding="ascii").strip().split()[0].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise CompositionError(f"Invalid SHA-256 in {hash_file}: {value!r}")
    return value


def _ref_identity(obj: object) -> tuple[int, int] | None:
    if hasattr(obj, "idnum") and hasattr(obj, "generation"):
        return (int(obj.idnum), int(obj.generation))
    return None


def _pdf_signature(obj: object) -> object:
    """Return a reader-independent signature without resolving references."""

    reference = _ref_identity(obj)
    if reference is not None:
        return ("reference", *reference)
    if isinstance(obj, DictionaryObject):
        return (
            "dictionary",
            tuple(
                (str(key), _pdf_signature(obj.raw_get(key)))
                for key in sorted(obj.keys(), key=str)
            ),
        )
    if isinstance(obj, ArrayObject):
        return ("array", tuple(_pdf_signature(item) for item in obj))
    if isinstance(obj, bytes):
        return ("bytes", bytes(obj))
    return (type(obj).__name__, str(obj))


def _raw(dictionary: DictionaryObject, key: str) -> object | None:
    try:
        return dictionary.raw_get(key)
    except KeyError:
        return None


def _resolved(obj: object) -> object:
    return obj.get_object() if hasattr(obj, "get_object") else obj


def _shallow_dictionary_copy(obj: object | None) -> DictionaryObject:
    result = DictionaryObject()
    if obj is None:
        return result
    source = _resolved(obj)
    if not isinstance(source, DictionaryObject):
        raise CompositionError(f"Expected a PDF dictionary, got {type(source).__name__}")
    for key in source.keys():
        result[key] = source.raw_get(key)
    return result


def _page_box(page: object) -> tuple[float, float, float, float]:
    box = page.mediabox
    return tuple(float(value) for value in (box.left, box.bottom, box.right, box.top))


def _check_source_pdfs(template: PdfReader, body: PdfReader) -> None:
    if template.is_encrypted:
        raise CompositionError("Encrypted template PDFs are not supported.")
    if len(template.pages) != PAGE_COUNT:
        raise CompositionError(
            f"Template has {len(template.pages)} pages; expected {PAGE_COUNT}."
        )
    if len(body.pages) < PAGE_COUNT:
        raise CompositionError(
            f"LaTeX body has {len(body.pages)} pages; expected at least {PAGE_COUNT}. "
            "The fixed section layout must emit all seven form pages."
        )
    expected = (0.0, 0.0, PAGE_WIDTH, PAGE_HEIGHT)
    for label, reader in (("template", template), ("body", body)):
        for index, page in enumerate(reader.pages, start=1):
            actual = _page_box(page)
            if any(abs(a - b) > 0.01 for a, b in zip(actual, expected)):
                raise CompositionError(
                    f"{label} page {index} MediaBox is {actual}; expected {expected}."
                )
            if int(page.get("/Rotate", 0)) != 0:
                raise CompositionError(f"{label} page {index} is rotated.")


def _clone_form_xobject(body_page: object, writer: PdfWriter) -> object:
    contents = body_page.get_contents()
    data = b"" if contents is None else contents.get_data()

    resources = _raw(body_page, "/Resources")
    if resources is None:
        cloned_resources = DictionaryObject()
    else:
        cloned_resources = resources.clone(writer)

    form = DecodedStreamObject()
    form.set_data(data)
    form.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/FormType"): NumberObject(1),
            NameObject("/BBox"): RectangleObject(
                [
                    FloatObject(0),
                    FloatObject(0),
                    FloatObject(PAGE_WIDTH),
                    FloatObject(PAGE_HEIGHT),
                ]
            ),
            NameObject("/Resources"): cloned_resources,
        }
    )
    group = _raw(body_page, "/Group")
    if group is not None:
        form[NameObject("/Group")] = group.clone(writer)
    return writer._add_object(form)


def _append_body_to_page(
    template_page: object,
    body_page: object,
    writer: PdfWriter,
    page_number: int,
) -> None:
    form_ref = _clone_form_xobject(body_page, writer)

    page_resources = _shallow_dictionary_copy(_raw(template_page, "/Resources"))
    xobjects = _shallow_dictionary_copy(_raw(page_resources, "/XObject"))
    form_name = NameObject(f"/JSPSBody{page_number}")
    if form_name in xobjects:
        raise CompositionError(f"Resource name collision on page {page_number}: {form_name}")
    xobjects[form_name] = form_ref
    page_resources[NameObject("/XObject")] = xobjects
    template_page[NameObject("/Resources")] = page_resources

    old_contents = _raw(template_page, "/Contents")
    if old_contents is None:
        raise CompositionError(f"Template page {page_number} has no /Contents entry.")
    combined = ArrayObject()
    if isinstance(old_contents, ArrayObject):
        combined.extend(old_contents)
    else:
        combined.append(old_contents)

    left, bottom, right, top = BODY_CLIPS[page_number - 1]
    width = right - left
    height = top - bottom
    overlay_commands = (
        "q\n"
        f"{left:.2f} {bottom:.2f} {width:.2f} {height:.2f} re W n\n"
        f"{form_name} Do\n"
        "Q\n"
    ).encode("ascii")
    overlay_stream = DecodedStreamObject()
    overlay_stream.set_data(overlay_commands)
    combined.append(writer._add_object(overlay_stream))
    template_page[NameObject("/Contents")] = combined


def _pdf_string_bytes(value: object) -> bytes:
    if hasattr(value, "original_bytes"):
        return bytes(value.original_bytes)
    if isinstance(value, bytes):
        return value
    return bytes(value)


def _append_metadata_trailer(path: Path, template: PdfReader) -> None:
    """Append a minimal trailer that reasserts the untouched original /Info.

    pypdf's incremental writer intentionally omits an unchanged /Info entry in
    its latest xref stream.  Some readers then hide the old metadata.  This
    final, object-free revision points back to the same original /Info object;
    it does not rewrite that object.
    """

    data = path.read_bytes()
    match = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", data)
    if match is None:
        raise CompositionError("Could not locate the incremental startxref.")
    previous_xref = int(match.group(1))

    root = template.trailer.raw_get("/Root")
    info = template.trailer.raw_get("/Info")
    identifiers = template.trailer.raw_get("/ID")
    if _ref_identity(root) is None or _ref_identity(info) is None:
        raise CompositionError("Template /Root or /Info is not an indirect object.")
    if identifiers is None or len(identifiers) != 2:
        raise CompositionError("Template does not have the expected two-part /ID.")

    current = PdfReader(path)
    size = int(current.trailer["/Size"])
    root_id, root_gen = _ref_identity(root)
    info_id, info_gen = _ref_identity(info)
    first_id, second_id = (_pdf_string_bytes(item).hex().upper() for item in identifiers)

    xref_offset = len(data) + 1
    trailer = (
        "\nxref\n"
        "0 1\n"
        "0000000000 65535 f \n"
        "trailer\n"
        f"<< /Size {size} /Root {root_id} {root_gen} R "
        f"/Info {info_id} {info_gen} R "
        f"/ID [<{first_id}> <{second_id}>] /Prev {previous_xref} >>\n"
        "startxref\n"
        f"{xref_offset}\n"
        "%%EOF\n"
    ).encode("ascii")
    path.write_bytes(data + trailer)


def _content_items(page: object) -> list[object]:
    raw_contents = _raw(page, "/Contents")
    if raw_contents is None:
        return []
    if isinstance(raw_contents, ArrayObject):
        return list(raw_contents)
    return [raw_contents]


def _same_pdf_ids(first: Iterable[object], second: Iterable[object]) -> bool:
    return [_ref_identity(item) for item in first] == [
        _ref_identity(item) for item in second
    ]


def _check_preserved_page_dictionary(
    source_page: object, result_page: object, page_number: int
) -> None:
    for key in source_page.keys():
        if str(key) in {"/Contents", "/Resources"}:
            continue
        if key not in result_page or _pdf_signature(source_page.raw_get(key)) != _pdf_signature(
            result_page.raw_get(key)
        ):
            raise CompositionError(
                f"Original page-dictionary entry {key} changed on page {page_number}."
            )

    source_resources = _resolved(_raw(source_page, "/Resources"))
    result_resources = _resolved(_raw(result_page, "/Resources"))
    if not isinstance(source_resources, DictionaryObject) or not isinstance(
        result_resources, DictionaryObject
    ):
        raise CompositionError(f"Invalid /Resources dictionary on page {page_number}.")
    for key in source_resources.keys():
        if str(key) == "/XObject":
            source_xobjects = _resolved(source_resources.raw_get(key))
            result_xobjects = _resolved(result_resources.raw_get(key))
            for name in source_xobjects.keys():
                if name not in result_xobjects or _pdf_signature(
                    source_xobjects.raw_get(name)
                ) != _pdf_signature(result_xobjects.raw_get(name)):
                    raise CompositionError(
                        f"Original XObject resource {name} changed on page {page_number}."
                    )
        elif key not in result_resources or _pdf_signature(
            source_resources.raw_get(key)
        ) != _pdf_signature(result_resources.raw_get(key)):
            raise CompositionError(
                f"Original resource entry {key} changed on page {page_number}."
            )


def verify_output(template_path: Path, output_path: Path, hash_file: Path) -> list[str]:
    expected_hash = _expected_hash(hash_file)
    actual_hash = _sha256(template_path)
    if actual_hash != expected_hash:
        raise CompositionError(
            f"Template SHA-256 mismatch: {actual_hash}; expected {expected_hash}."
        )

    template_bytes = template_path.read_bytes()
    output_bytes = output_path.read_bytes()
    if not output_bytes.startswith(template_bytes):
        raise CompositionError("Output does not contain the exact template bytes as its prefix.")

    template = PdfReader(template_path)
    output = PdfReader(output_path)
    if len(output.pages) < PAGE_COUNT:
        raise CompositionError(
            f"Output has {len(output.pages)} pages; expected at least {PAGE_COUNT}."
        )

    for index, (source_page, result_page) in enumerate(
        zip(template.pages, output.pages[:PAGE_COUNT]), start=1
    ):
        if _ref_identity(source_page.indirect_reference) != _ref_identity(
            result_page.indirect_reference
        ):
            raise CompositionError(f"Page object identity changed on page {index}.")
        source_contents = _content_items(source_page)
        result_contents = _content_items(result_page)
        if len(result_contents) != len(source_contents) + 1:
            raise CompositionError(f"Unexpected /Contents structure on page {index}.")
        if not _same_pdf_ids(source_contents, result_contents[: len(source_contents)]):
            raise CompositionError(f"Original content reference changed on page {index}.")
        source_data = source_page.get_contents().get_data()
        result_source_data = b"".join(
            item.get_object().get_data() for item in result_contents[: len(source_contents)]
        )
        if source_data != result_source_data:
            raise CompositionError(f"Original content bytes changed on page {index}.")
        command_data = result_contents[-1].get_object().get_data()
        left, bottom, right, top = BODY_CLIPS[index - 1]
        expected_commands = (
            "q\n"
            f"{left:.2f} {bottom:.2f} {right - left:.2f} {top - bottom:.2f} re W n\n"
            f"/JSPSBody{index} Do\n"
            "Q\n"
        ).encode("ascii")
        if command_data != expected_commands:
            raise CompositionError(f"Body clipping command changed on page {index}.")
        _check_preserved_page_dictionary(source_page, result_page, index)
        if any(
            abs(a - b) > 0.01
            for a, b in zip(_page_box(result_page), (0.0, 0.0, PAGE_WIDTH, PAGE_HEIGHT))
        ):
            raise CompositionError(f"Output MediaBox changed on page {index}.")

    for index, page in enumerate(output.pages[PAGE_COUNT:], start=PAGE_COUNT + 1):
        if any(
            abs(a - b) > 0.01
            for a, b in zip(_page_box(page), (0.0, 0.0, PAGE_WIDTH, PAGE_HEIGHT))
        ):
            raise CompositionError(f"Draft overflow page {index} has an invalid MediaBox.")
        if int(page.get("/Rotate", 0)) != 0:
            raise CompositionError(f"Draft overflow page {index} is rotated.")

    for key in ("/Root", "/Info"):
        if _ref_identity(template.trailer.raw_get(key)) != _ref_identity(
            output.trailer.raw_get(key)
        ):
            raise CompositionError(f"Trailer {key} reference changed.")
    if _pdf_signature(template.trailer.raw_get("/ID")) != _pdf_signature(
        output.trailer.raw_get("/ID")
    ):
        raise CompositionError("Trailer /ID changed.")
    if dict(template.metadata or {}) != dict(output.metadata or {}):
        raise CompositionError("Effective document metadata changed.")

    template_size = int(template.trailer["/Size"])
    original_page_ids = {
        page.indirect_reference.idnum for page in template.pages
    }
    pages_reference = template.trailer["/Root"].raw_get("/Pages")
    pages_identity = _ref_identity(pages_reference)
    original_pages_tree_ids = set() if pages_identity is None else {pages_identity[0]}
    appended = output_bytes[len(template_bytes) :]
    appended_object_ids = {
        int(value) for value in re.findall(rb"(?m)^(\d+) 0 obj\b", appended)
    }
    unexpected_revisions = {
        value
        for value in appended_object_ids
        if value < template_size
        and value not in original_page_ids
        and value not in original_pages_tree_ids
    }
    if unexpected_revisions:
        raise CompositionError(
            "Original non-page objects were redefined: "
            + ", ".join(str(value) for value in sorted(unexpected_revisions))
        )

    overflow_page_count = len(output.pages) - PAGE_COUNT
    page_count_message = (
        "original metadata, page-object IDs, resources, and MediaBox preserved; "
        f"{overflow_page_count} draft overflow page(s) appended"
        if overflow_page_count
        else "original metadata, page-object IDs, resources, MediaBox, and page count: preserved"
    )
    return [
        f"template SHA-256: {actual_hash}",
        f"exact template prefix: {len(template_bytes)} bytes",
        "original content streams: unchanged and still referenced",
        page_count_message,
        "LaTeX body: appended as clipped Form XObjects on 7 form pages",
    ]


def compose(template_path: Path, body_path: Path, output_path: Path, hash_file: Path) -> list[str]:
    if pypdf.__version__ != PINNED_PYPDF_VERSION:
        raise CompositionError(
            f"This project is tested with pypdf {PINNED_PYPDF_VERSION}, "
            f"but {pypdf.__version__} is installed. Install requirements.txt exactly."
        )
    if output_path.resolve() in {template_path.resolve(), body_path.resolve()}:
        raise CompositionError("Output must be different from both input PDFs.")
    expected_hash = _expected_hash(hash_file)
    actual_hash = _sha256(template_path)
    if actual_hash != expected_hash:
        raise CompositionError(
            f"Template SHA-256 mismatch: {actual_hash}; expected {expected_hash}. "
            "Do not update the hash without remeasuring all protected boxes."
        )

    template_reader = PdfReader(template_path)
    body_reader = PdfReader(body_path)
    _check_source_pdfs(template_reader, body_reader)

    writer = PdfWriter(str(template_path), incremental=True)
    for index, (template_page, body_page) in enumerate(
        zip(writer.pages, body_reader.pages[:PAGE_COUNT]), start=1
    ):
        _append_body_to_page(template_page, body_page, writer, index)
    for body_page in body_reader.pages[PAGE_COUNT:]:
        writer.add_page(body_page)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(output_path.name + ".tmp")
    try:
        writer.write(temporary)
        _append_metadata_trailer(temporary, template_reader)
        messages = verify_output(template_path, temporary, hash_file)
        temporary.replace(output_path)
    finally:
        if temporary.exists():
            temporary.unlink()
    return messages


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", required=True, type=Path)
    parser.add_argument("--body", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--hash-file", required=True, type=Path)
    return parser


def main() -> int:
    args = _parser().parse_args()
    try:
        messages = compose(args.template, args.body, args.output, args.hash_file)
    except (CompositionError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Created {args.output}")
    for message in messages:
        print(f"  OK  {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
