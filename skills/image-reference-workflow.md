# Nano Banana 3: reference images and the image catalog

Use this to keep a character, product, or brand consistent, or to reuse images that already exist.

## Reference images for generate_image

Pass up to 14 references from any source:
- image_url, image_base64, or an asset_id from an earlier result;
- catalog_id, or catalog_ids (a JSON array), for images in the image catalog;
- reference_name / reference_names for named references in ~/.config/nanobanana/references.yaml (see list_reference_images);
- input_image_path_1..3 or reference_images (a JSON array) for server file paths.

Then describe what is the same and what changes:
"Same woman, same wavy brown hair and teal blazer. New scene: reading in a sunlit library."

## Working with the image catalog

1. search_catalog(query="woman at laptop in a home office") finds existing images. An empty query lists the newest.
2. get_catalog_image(catalog_id=...) pulls one onto the server and shows a preview (optional; tools also accept catalog_id directly).
3. edit_image(catalog_id=..., instruction="...") edits it. The edited copy is saved back to the catalog with its own catalog_id.

generate_image also checks the catalog for a near-duplicate and offers it instead. Set skip_asset_check=true to generate anyway.
