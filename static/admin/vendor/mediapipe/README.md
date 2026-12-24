# MediaPipe Tasks Vision (vendored)

Used by `static/admin/recorder-fx.js` to cut the person out of the camera picture (Blur / Image backgrounds in the
admin recorder). Loaded only when such a background is chosen.

- `vision_bundle.js`, `wasm/vision_wasm_internal.js`, `wasm/vision_wasm_internal.wasm`: npm package
  `@mediapipe/tasks-vision` 1.5.0 (the IIFE bundle, global `Vision`; source-map line removed)
- `selfie_segmenter.tflite`: Google's MediaPipe selfie segmenter model (float16, 256×256),
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite
- License: Apache 2.0 (`LICENSE`); the package's full NOTICE is at https://www.npmjs.com/package/@mediapipe/tasks-vision

To update: `npm pack @mediapipe/tasks-vision`, copy the same files, keep this list current.
