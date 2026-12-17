# Multimodal resource fixtures (offline)

This benchmark stays fully offline and deterministic. Multimodal samples carry
**resource descriptors**, not media bytes. The fixture
`tests/fixtures/media_resources.jsonl` demonstrates the descriptor shape used by
`evaluators/multimodal.py`.

## What the fixture contains

| resource_id | modality | role | ref (placeholder) | mime_type |
| --- | --- | --- | --- | --- |
| res-img-01 | image | input | fixtures/media/img-01.png | image/png |
| res-aud-01 | audio | reference | fixtures/media/aud-01.wav | audio/wav |
| res-doc-01 | document | expected | fixtures/media/doc-01.pdf | application/pdf |

The `ref` values are placeholder paths/hashes. No image, audio or document
file is committed, and the validator never reads pixels, audio samples or
document text.

## Descriptor contract

Each record must be an object with:

- `resource_id`: unique non-empty string;
- `modality`: one of `text`, `image`, `audio`, `video`, `document`;
- `role`: one of `input`, `reference`, `expected`, `context`;
- `ref`: local path, URI or content hash;
- `mime_type`: non-empty MIME string;
- `metadata`: optional object (free-form, e.g. `placeholder`, dimensions, hash).

`validate_multimodal_resources` rejects unknown modalities/roles and duplicate
`resource_id`s. It does not resolve or open `ref`.

## Adding a real multimodal sample

1. Keep the actual media outside this repository (license/permitting first).
2. Record a descriptor in the sample's `resources` list; point `ref` at the
   approved local path or a content hash.
3. Add a matching fixture descriptor only when the offline test needs to
   validate the shape; mark it `placeholder: true` in `metadata`.
4. Do not call a vision/audio model from the evaluator modules; model scoring
   belongs to a separate runner adapter.
