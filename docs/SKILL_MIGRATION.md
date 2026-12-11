# Updating image skills for the Nano Banana 3 server

For skills written against the previous server (Shaun, Rich, Jennifer, Sophia, the workflow and
carousel skills, and the model selector).

| Old | New |
|---|---|
| `mcp__nanobanana-remote__generate_image` | `mcp__RemoteNanoBanana__generate_image` (the prefix depends on the client's connector name) |
| `model`, `model_tier`, `gemini-3-pro-image` | Remove. There is one model. |
| `ImageCreativeAssets` cataloging step after generating | Remove. Outputs are cataloged automatically and carry a `catalog_id`. Use `tags`, `project`, `subject`. |
| Mac paths such as `/Users/...` as references | `reference_name`, or `catalog_id` |
| The model-selector skill | Retire it. |

Rules for edit templates:

- One change per turn.
- End with a keep clause: "Keep the face, pose, clothing and layout exactly."
- Leave `resolution` empty to keep the source size.
- To change only the background: `mask_target="<the subject>", mask_inverse=true`.

Long calls return a `job_id`: call `get_job` and do not repeat the original call.

The reference registry (`~/.config/nanobanana/references.yaml`) accepts `name: catalog:<id>`.
