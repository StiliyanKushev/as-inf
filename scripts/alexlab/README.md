# AlexLab

The [short results guide](RESULTS.md) covers the four images from one run, the controls to try first and the limits of each result.

For the short version, open **Start here** in the [local gallery](gallery.py) after building the full study. It writes `start.html` beside `findings.html` with the original PNGs behind the examples. The page appears only when all illustrated runs, the verified Alex portrait and the linked comparisons are present. It contains private photos, so keep it with the local study files. The [full notes](FINDINGS.md) and [Alex Light instructions](#open-alex-light) are available directly from the repository.

Try [Alex Shade](#open-alex-shade) for the latest controls. It keeps both face versions, adds a fourth file to check the light and lets you retain General Edit for the final steps after dropping the photo. The smaller [Alex Light](#open-alex-light) compares just the two faces and the first scene. See the [experiment findings](FINDINGS.md) for what went wrong as well as what worked.

The starting point is the [saved Krea graph](../../workflows/final-kurva-maker-krea2-prealex-alex-finish-feathered.json) at d71b560. Its filename predates these tests. The saved control uses a fixed quarter-width shift. The runner rejects feathered modes. Treat configuration 017 as a control, including its weaknesses.

## Run under a memory cap on the lab PC

The three-model trial crossed a desktop's memory limit while loading Z-Image after Krea and Klein. The kernel reported an out-of-memory kill of Python with about 48 GiB anonymous resident and all 16 GiB swap already used. Preserve intermediate PNGs. Launch the private ComfyUI server with its own limit, separate from the terminal that supervises experiments.

[guarded_comfy.py](guarded_comfy.py) is the launcher tested with Linux cgroup v2, a systemd user session, the private 0.43.0 checkout and the local GPU. Here `core` points to that checkout and `python` to its Python executable. Set the normal model paths and custom node allowlist for that checkout. On this Distrobox setup the actual systemd hierarchy is visible below `/run/host/sys/fs/cgroup`. On a native system use `/sys/fs/cgroup`. Verify the slice path for the local system.

```sh
scope="alexlab-check-$$"
base="/run/host/sys/fs/cgroup/user.slice/user-$(id -u).slice/user@$(id -u).service/app.slice"
systemd-run --user --scope --quiet --unit="$scope" -p MemoryMax=24G -p MemoryHigh=18G \
  -p MemorySwapMax=0 -p OOMPolicy=kill "$python" scripts/alexlab/guarded_comfy.py \
  --scope-path "$base/$scope.scope" --core "$core" --check-only -- --port 18319
```

Remove `--check-only` for the real launch. The check verifies membership, available memory and read-back of the limits. The helper supplies the verified directory to the lab process if its container cannot resolve the host cgroup namespace. It enables disk-backed loading, disables pinned memory and asynchronous offload, and reserves VRAM on the 3090 Ti. See [systemd resource controls](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control) and [the Linux memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Use the scope's `memory.peak`, `memory.swap.peak`, `memory.stat` and `memory.events` during the run. Protecting the desktop can terminate an oversized job. The cap only covers memory charged to the scope. It cannot reserve the whole machine against other programs. A new execution backend or memory policy can also change the pixels for a fixed seed. Keep new comparisons together and repeat the controls.

## Reproduce the experiments

These are finite API jobs. They never provision a GPU, send a chat message or alter the saved workflow. Use Python 3.12 and run the commands below from the repository root. Start the project's pinned ComfyUI server with the patched Krea2 Edit, AS-INF and FameGrid nodes on loopback. Use a separate queue for experiments. First check the graphs without renting anything.

```sh
python3 -m unittest discover -s scripts/alexlab -v
python3 scripts/alexlab/experiment.py --dry-run --suite ablate --batch A --scenes beach stairs plaza
python3 scripts/alexlab/experiment.py --dry-run --suite composition --batch D --scenes beach stairs plaza
```

The versioned [model manifest](assets.json) supplies file sizes, source revisions and SHA-256 digests. The main deployment scripts install the existing style adapters. The command below retrieves only the public weights listed on its command line, skipping files that already verify. For a populated network volume, use the verification mode first.

```sh
python3 scripts/alexlab/assets.py --verify-only turbo krea_text krea_vae general
python3 scripts/alexlab/assets.py identity id12
```

The default model directory is /workspace/ComfyUI/models. An optional --models directory can be registered with ComfyUI. When the shared volume is slow, staging.py can copy selected existing files into a temporary local cache with a generated paths.yaml. Check free disk, shared RAM and the container memory limit before using a RAM cache. Keep output files on persistent storage or copy them back and verify them before ending the rental.

Place your three licensed, fully clothed adult scene photos in ComfyUI/input as alexlab_beach.png, alexlab_stairs.png and alexlab_plaza.png. The private pictures and render files stay outside Git. Copy the six assets/persona_refs PNGs there too. Use these exact aliases for the saved graph.

| Input alias | Source in assets/persona_refs |
|---|---|
| alexsparks_front.png | persona_front_neutral.png |
| alexsparks_three_quarter_left.png | persona_three_quarter_left.png |
| alexsparks_three_quarter_right.png | persona_three_quarter_right.png |
| alexlab_smile.png | persona_front_smile.png |

The scripts use the prompt in fixed_compiled_prompt.txt for the 017 beach replay. The remaining descriptions are in experiment.py. These comparisons intentionally fix the text sent to the image model. They do not measure changes caused by Qwen or Ollama. A different scene, portrait, precision or ComfyUI revision can change the outcome even with the same seed.

```sh
python3 scripts/alexlab/experiment.py --suite ablate --batch A --scenes beach stairs plaza
python3 scripts/alexlab/stage_inputs.py --batch A --scenes beach stairs plaza
python3 scripts/alexlab/experiment.py --suite transfer --batch B --scenes beach stairs plaza
python3 scripts/alexlab/experiment.py --suite wearing --batch C --scenes beach plaza
python3 scripts/alexlab/experiment.py --suite composition --batch D --scenes beach stairs plaza
```

The default location is /workspace/ComfyUI/output/AlexLab-2026-12-14. The runner checks the queue, submits one case, waits for completion and records the graph, runtime, cache hits and file hashes. It refuses to overwrite a changed case and stops before submitting a new case after the time or count limit. A submission can finish beyond that limit. The limit does not stop or bill a pod. Inspect pending.json and the ComfyUI history after a disconnect. Never queue another chargeable run until the status of the first one is known.

| Suite | Intervention | Readout |
|---|---|---|
| ablate | 017, isolated second-pass model, prompt, portrait and bare edit stack | Scene, identity, finishing, colour match, resized post |
| transfer | Frozen 8-bit scene, full vs cropped portrait, explicit outfit text, two adapters | Wardrobe, expression, glasses, background changes |
| wearing | Same scene and crop, eye-colour clause, short instructions, system text, face boost | Accessories and pose |
| composition | General Edit only, spatial alignment and attention boost | New setting, seam and source copying |
| glasses | Fixed first scene from seed 27012026. Vary only the identity seed, eye-colour clause and outfit text | Accessory retention, uncovered eyes control |
| verify | Repeat the two 017 passes with the same text | First-pass seed variation, second-pass changes |
| sample | Matched sampler, schedule and reference-strength settings | Test transfer of published recipes to editing |
| camera and cam_edit | Plain prompt, phone cues, focus cues, negative conditioning and CFG | Compare unconditioned generation and editing separately |
| styles | Different style LoRAs with the same General Edit first pass | Background texture, skin and clipping |
| adapters and single | Dual conditioning with V2, V1.2, General Edit or other placements | Face consistency and pose, measured separately |
| raw | Distilled and undistilled Krea settings | Separate checkpoint and compute effects where possible |

The six paths in klein.py are standalone native FLUX.2 Klein tests. Copy the source and first-pass stages of the A control as alexlab_source_SCENE_SEED.png and alexlab_scene_SCENE_SEED.png respectively. Use the actual scene name and decimal seed. The local server default for this script is 127.0.0.1 port 18319. Use --only to select individual cases, and check the trained adapter against staging.py before running the trained variant.

## Review single photographs

The local gallery also builds **impressions.html** with all six of WTO, WTH, TV, TW, TS and PA present. Sixteen scenes each appear once. The assignment is fixed before scoring and hides settings. Rate everyday phone plausibility and whether you would keep the frame separately. Mark familiar scenes, especially the dog. After rating all 16, inspect each matched alternative, including the version before or after Light. Export the local notes if you want to keep them across browsers. No ratings are transmitted.

These are synthetic pictures. There are no real-photo controls or hidden human test subjects. Neither [ratings of Instagram accounts](https://www.sciencedirect.com/science/article/pii/S0160791X24002537) nor [brand attitudes in a snapshot experiment](https://www.sciencedirect.com/science/article/pii/S0747563217305411) establish how an individual picture will look to you. Only one version per location gets a first impression, so the review is a way to find the next defect to test. Use **first-look.html** to compare more settings on the same scenes.

### Check background details alongside phone photos

Open **Phone or generated?** in the local report, or open `details.html`. The 32 views mix 16 public iPhone photos and 16 generated posts. Each source appears once. Give the first response before opening the photo credits or looking at the originals. You can mark familiar views, add a note, resume, inspect both kinds of error and export your responses locally. The trial uses a fixed order. Reloading after seeing the answers cannot reproduce a first impression.

The [positions](context_views.json) were chosen by hand after viewing the posts and controls. Each 192 px square omits the main face. The browser decodes the original, centres a 4∶5 crop, scales it to 960 × 1200 and draws that detail without a separate JPEG conversion. Locations, source resolution, compression, time of day and depth of field are uncontrolled. The answers are useful for inspecting individual details. They do not measure a general success rate.

For the original private study only, run the following after [fetching the public comparisons](#input-colour-and-real-camera-check), the ISO group and the shadows group. The [builder](context_review.py) checks for the exact inspected posts. Repeating an experiment with a different image requires checking the crop and recording a new digest first. Rebuild the gallery to add the link. No camera files, personal photos or ratings belong in this repository.

~~~sh
python3 scripts/alexlab/context_review.py "$lab"
~~~

## Open Alex Shade

[Alex Shade](alex-shade.json) keeps [Take Two](#open-alex-take-two) available and adds a fourth output. It tests a specific complaint about the identity pass. It can brighten the face even when a hat shades it or the person is standing in front of a bright sky.

Open the **Alex Shade** control panel. Leave the first request empty for a new take from the chosen photo. For text only, choose **None** and describe a scene. One run keeps four files under `output/AlexShade/`.

| File | What to check |
|---|---|
| scene | Pose, hands, props, background and incoming light before Alex |
| portrait | Likeness after the head edit, before the Z pass |
| light | The prior lightly redrawn face at denoise 0.15 |
| shade | A separate attempt to recover some of the first render's face brightness |

Use the **Shade vs Light** slider on the top right. The **Lighting decision** below it says whether the adjustment ran. Matching frames are expected when the faces are already close in lightness, when two estimates disagree or when registration fails. For a first test, keep **rolloff**, **amount 0.80** and **fraction 0.10**. Amount is a ceiling. Set it to zero to test bypass. Fraction sets the averaging radius relative to the width of the face. The other methods are experiments, some of which lost dark reflections in sunglasses. Check the mouth, eyes, hat and hairline around the boundary. The adjustment estimates broad differences between the generated scene and Light. It never uses the original person's face as a donor.

**Keep General Edit after photo release** starts off. Try it with **manual** mode and one literal instruction that names both the change and any detail easily lost. It keeps the edit model active for the remaining text steps. The model no longer receives the photo in those steps. The setting affects only the last sampler in the reference branch. The separate text-only sampler and earlier release inside paint marks keep their original wiring. Use **new take** with the switch off for scene variations.

Use the dependencies and fresh ComfyUI 0.43 checkout in [Restore Alex Light](#restore-alex-light). Install this variant separately. It adds the [face segmentation weights](https://github.com/yakhyo/face-parsing/releases/tag/weights), 53,374,205 bytes. A matching installation of Take Two can share the same root. An existing file with different contents stops setup. With `--archives`, supply `resnet18_v2.onnx` next to the two plugin archives. The installer checks the file hash before use. The optional `--plain` build replaces the sliders with saved previews.

~~~sh
python3 scripts/alexlab/setup_light.py "$COMFY" --shade
python3 scripts/alexlab/setup_light.py "$COMFY" --shade --verify-only
~~~

For private checks on a machine that has the saved lab sources, [shade_replay.py](shade_replay.py) exports a frontend workflow and API graph per case. The [browser test](check_light_browser.cjs) verifies each export before submitting it. Keep the same server open while checking all slider layers. The [CPU replay](check_shade_ui.py) instead exercises the final branches on 18 committed experiment definitions and private saved inputs. Use an isolated CPU instance on port 18323 for that test.

~~~sh
python3 scripts/alexlab/shade_replay.py --core "$COMFY" --lab "$lab" --out "$replay" --case edit follow sunset
for sample in edit follow sunset
do
  node scripts/alexlab/check_light_browser.cjs "$replay" "$sample" --run
  python3 scripts/alexlab/check_shade_ui.py --core "$COMFY" --lab "$lab" --browser "$sample" --replay "$replay"
done
python3 scripts/alexlab/check_shade_ui.py --core "$COMFY" --lab "$lab" --out "$lab/shade-bounds.csv" --run
~~~

For the complete local **Alex Shade** chapter, export and run `follow edit sunset empty marked beach take` in the same way, using a fresh replay folder. The `marked` export also needs `--mask` with the name of the privately painted stairs image in the input folder. The bookshop sample (`empty`) checks the plain layout and bypass. The unedited default (`take`) has an empty scene request and no source. Keep all seven browser records. The [gallery check](shade_gallery.py) verifies the four saved stages and ensures that only one node changed between the two plaza runs. If you have the original lab captures, run the following check on the posted files.

~~~sh
python3 scripts/alexlab/check_shade_posts.py "$lab" --out "$lab/shade-posts.csv"
~~~

The shoulder measurement belongs to a specific sunset frame. If its pixels differ on a new run, check the shoulder location in the new frame before using those coordinates. The [results](FINDINGS.md#which-stage-lost-the-shadow-in-the-live-test) list the measurements from the verified run.

## Open Alex Take Two

[Take Two](alex-take-two.json) is a separate experiment that combines three promising changes. The first render can let go of selected details two steps early. The identity pass can ask a separate question about eyewear and check whether it reached a neighbour's hair. You still get the first scene, Alex before Z, and Light. The last two are 1080 × 1350 posts. Leave the older workflow installed in its own checkout for an independent comparison.

1. Pick a scene and frame it with the fixed crop. Leave the request empty for a related shot. Start with **new take**. **Move visitors** asks the model to move bystanders and can add people where there were none. With no photo, describe a full scene. A blank request without a photo opens a bakery example.
2. Leave **earlier_by** at zero on your first run. If it repeats a visitor, right-click the scene, open [Mask Editor](https://docs.comfy.org/interface/maskeditor) and brush over the visitor on **Mask Layer**. Save, check the crop and set **earlier_by** to 2. Try 1 for less change. Avoid crossing railings or heads you want to keep. Leave the paint layer empty.
3. Keep the scene seed fixed while you compare. At the default 5 of 8 steps, a setting of 2 uses the reference for three steps in the marks and five elsewhere. All remaining steps use the same text. This runs two extra short samplers when the selection is active. It can change nearby pixels and lines. For a strict comparison, look at the first saved scenes too. The automatic caption for Alex can change when a part of the background moves.
4. **Check eyewear** looks at the generated take. If the scene already lost the sunglasses, change the scene request. If Alex lost them, edit the details field. That field replaces the automatic description. **Outfit only** reads clothing without the separate question. **Head and eyewear** adds a cropped view for the caption only. **Manual** leaves the details to you.

5. Inspect both sliders. The first compares Light with the inspiration or the first render. The second shows the effect of Z on Alex. The **Guidance used** preview below the controls reports the two cutoffs and the selected percentage. A transparent PNG can also contain a mask. Zero disables it. With zero marks inside the crop, the second scene branch is skipped.

The selection is a binary mask on the latent grid. There is no shifted grid, feathering of the reference or added background blur. Hair checking is a heuristic for a single main face. It can cut long hair or miss a neighbour. If two people have similar prominence the edit can stop. Check the original scene. Hands, smile, shadow and a coherent room still need review.

The [current eyewear question](FINDINGS.md#what-made-the-bookshop-grow-glasses) checks for a frame over the nose and along the temple. The caption filter can remove simple negatives such as “no sunglasses visible” without losing the pose or outfit. If a sentence still mentions glasses after a definite absence, the editor drops that sentence. Check the identity text. If the editor adds clear glasses to bare eyes, enter just the outfit, pose and expression in the details field. That bypasses the extra questions.

### Restore Take Two

Use the clean ComfyUI checkout, portrait and dependencies in [Restore Alex Light](#restore-alex-light). Run these commands from the repository. Add `--plain` to both commands to omit rgthree. It stores a separate workflow with the output images in place of the sliders.

~~~sh
python3 scripts/alexlab/setup_light.py "$COMFY" --take-two
python3 scripts/alexlab/setup_light.py "$COMFY" --take-two --verify-only
~~~

The installer shares the same eleven model files and one detector as Light. It keeps existing matching files and refuses to replace different ones. On start, open **alex-take-two**. The private references and any files made by Mask Editor stay under the selected ComfyUI input directory. Back those up separately if you want to reopen an edited workflow elsewhere. Empty inputs work with the bundled Alex portrait.

Use a frontend with the [masked colour fix](https://github.com/Comfy-Org/ComfyUI_frontend/commit/2749487). A saved mask creates a new file. The crop helper keeps the frame for the editor preview and saved file. Selecting a different photograph should reset it. Recheck the selection if the frontend changes. The [browser checks](check_light_browser.cjs) compare exported controls with [the builder](take_two.py). The [replay check](take_replay.py) tests that only alpha changed on a marked screenshot. The [pixel check](check_take_two.py) reads saved files and both sides of the two sliders before the server exits.

### Replay the two eyewear failures

The [before and after comparison](FINDINGS.md#did-the-reading-actually-change-the-final-eyes) uses six browser jobs. Start the isolated test server with the cache enabled and the original private plaza file in its input directory. Use a fresh replay folder. Keep the same server running until the files behind the comparisons have been archived.

~~~sh
set -- takeold take aloneold alone clear plaza
python scripts/alexlab/take_replay.py --core "$COMFY" --out "$REPLAY" --case "$@"
for case_name do
  node scripts/alexlab/check_light_browser.cjs "$REPLAY" "$case_name" --run || exit 1
done
python scripts/alexlab/take_proof.py --root "$LAB" --core "$COMFY" --replay "$REPLAY" --case "$@" --frames --write
~~~

The [earlier classification test](lens_check.py) separately reads the 18 scenes produced by [lenses.py](lenses.py). Run with `--lab "$LAB" --action list` for the order, then assign visible eyewear in a private JSON object keyed by the image pixel digest. Choose `DARK`, `CLEAR`, `NONE` or `UNSURE` without inspecting the model answers. Use `--labels "$LABELS" --core "$COMFY" --action ask` and then `--labels "$LABELS" --action score`, retaining the same lab argument.

## Open Alex Light

[Alex Light](alex-light.json) saves the first take, Alex before Z, and Alex after a small redraw. It lives alongside the older experiments. Use the same first render to decide whether the last step improved the picture and whether you still recognise Alex.

1. Select an inspiration photo and adjust the fixed 4∶5 box. Leave the scene request blank in **new take** mode for a first try. A written request adds a change. **Manual** replaces the scene description while keeping the image input. With no image the request describes the whole scene. Leave both blank to run the bakery example.
2. Leave **Keep these details** empty for automatic wardrobe and pose notes on the new frame. If something goes missing, copy the useful words from the identity preview below and add one explicit cue such as “Keep her gentle smile.” Typing here replaces the automatic notes. Check the first take before trying to fix a problem with Alex.
3. Keep the scene seed fixed to compare edits. **Guide with photo** uses the aligned image and edit adapter for the first four of eight steps, then drops them and continues on the same latent with text. Five is worth testing if the pose drifts. A step count has no fixed relationship to a percentage resemblance. With no photo all eight steps use just the scene text.
4. The bundled 1024 px Alex portrait has a matching head crop. Check the crop if you replace it. The editor sees the whole new scene and this portrait. Automatic background protection keeps the edit around the head. Two similarly prominent people or a large pose change can stop the edit. Review the saved scene. Another seed, one clear subject, or an explicit mask on the generated scene can resolve this. Use the same mask on both **Keep scene** nodes if editing their connections.
5. **Light** uses Z-Image Turbo with five steps, DPM++ 2M SDE, beta and denoise 0.15. The first slider compares Light with the cropped reference or the first render. The second compares Light with the result before Z. In the classic canvas, move the mouse across a comparison and move away to see Light alone. The older 0.33 setting often changed who the person looked like.

The three PNGs go under `output/AlexLabLight/`. **Scene** is the 1024 × 1280 Krea frame at default settings. Klein processes 1088 × 1360. Both **portrait** and **light** come from the scene composite, resized from 1024 × 1280 to 1080 × 1350 at the default. Colour near the edited head is matched to its surroundings. Keep the originals when comparing artefacts. This is a posting workflow. There is no 4K detail stage, scene depth guidance, feathered reference offset, Alex LoRA, added background blur, external chat service or global colour grade.

### Restore Alex Light

Use the research branch with the [portrait](../../assets/persona_refs/persona_front_neutral.png) present as an image. In a separate [ComfyUI 0.43 checkout](https://github.com/Comfy-Org/ComfyUI/tree/4845e7a3ffc48a6961f15824239e9042cc7d4ad1), install ComfyUI's Python dependencies and an OpenCV build with YuNet and DNN support. The installer uses curl, Python and the two project node packages. Run it from this repository in that Python environment. Set `COMFY` to the clean checkout.

~~~sh
python3 scripts/alexlab/setup_light.py "$COMFY"
python3 scripts/alexlab/setup_light.py "$COMFY" --verify-only
~~~

The first command verifies existing files and retrieves missing ones, roughly 62 GiB if empty. It refuses to overwrite different versions. Keep this checkout separate from pods with a patched Krea node. [setup_light.py](setup_light.py) and [assets.json](assets.json) give the model paths, revisions, sizes and digests. The plugins are [stock Krea2 Edit](https://github.com/lbouaraba/comfyui-krea2edit/tree/13ef60f20828949becada815d3cbc371eb5ccaab) and [rgthree](https://github.com/rgthree/rgthree-comfy/tree/2c5342a8cb0eaecaabf61435a5f37dd594c510ba). To skip rgthree, add `--plain` to both commands and open `alex-light-plain.json` instead. For offline installation, stage the verified weights, detector and `--archives` folder with `comfyui-krea2edit.tar.gz` and optionally `rgthree-comfy.tar.gz`. The verification command is offline.

Start the separate ComfyUI and open **alex-light** under Workflows. For the memory-limited local setup above, the browser checks used `--cache-lru 8`, Python 3.12, PyTorch 2.14.0+cu130, OpenCV 5.0.0.93 and frontend 1.51.10. This is the tested environment. Versions can change results even when names and seeds match.

### Browser checks for Alex Light

The checks below are for reproducing the lab test. They require the original private study files for named scenes, Chromium, playwright-core, and a private local server on port 18319. Use a fresh replay directory. With no lab pictures choose only `--case default plain` and use those names in the last command too. The full verification requires the default installation with the comparison plugin. The plain graph uses Save Image previews. Review the API export without `--run` first. Do the pixel checks before stopping the server, since the slider inputs are temporary.

~~~sh
python3 scripts/alexlab/light_replay.py --core "$COMFY" --lab "$lab" --out "$replay"
node scripts/alexlab/check_light_browser.cjs "$replay" sofa
node scripts/alexlab/check_light_browser.cjs "$replay" default --run
python3 scripts/alexlab/check_light_pixels.py --core "$COMFY" --lab "$lab" --replay "$replay" --case default --out "$replay/default.csv"
~~~

Repeat the last two commands with each remaining name, changing the CSV path. The browser test for the sofa without `--run` also forces a new preview URL and switches photos, checking crop retention and reset. The pixel test requires identical comparison inputs and records the differences between rerenders separately.

## Compare a phone label with things visible in a photograph

[MotuArt's 48 pictures](https://motuart.com/guides/ai-photo-realism) inspired this question. Their reviewer was an AI. One prompt included both everyday objects and off-centre framing. We separate them, use a different model and leave the realism decision to the reviewer.

The [ordinary photo test](ordinary_photo.py) uses the same generation path as the quarter setting in the street trial. Only the request changes at each seed. The test uses the Alex portrait, eight Euler steps, simple scheduling and a 1088 × 1360 canvas. Her portrait contributes 25% of the first step and guides the other seven steps. There is no scene photograph or subsequent face redraw. The post is a 1080 × 1350 copy.

Run each batch separately on the guarded server after setting the lab directory. PB and PC change only the seed. PD fills in the three two-cue combinations at the first two seeds. PA, PB and PC each include the plain scene, a phone label alone, lighting alone, signs of use alone, framing alone and all three visible cues together. The phone label appears only in its own condition.

```sh
python scripts/alexlab/ordinary_photo.py --root "$LAB/local" --lab "$LAB" --batch PA --dry-run
```

Remove `--dry-run` to execute. The gallery names the conditions. Before looking at each label, check the following.

* In the hallway, look for the shoulder turn, lit hair edge and left cheek, the slipper on its side and the umbrella. In the laundry, check the washer door reflection, under-chin shadow, towel and sock. At the cafe, compare the light on the face with the light on the table and look for the tea string and napkin.
* Record what is clearly pictured, obscured or ambiguous. Compare the location of the head and the lean of fixed vertical objects. Flag malformed hands, repeated people, text and objects that appear to float. Using the same seed cannot freeze the composition.
* Decide separately whether the shot feels like an ordinary snapshot. A detectable cue or a change to the face score cannot settle that question.

Run `python scripts/alexlab/check_ordinary.py --lab "$LAB" --batch PA` after a full batch. It checks all saved files, prompts, model controls and posting conversions. It measures the horizontal centre of the face box as a fraction of width, the median tilt of long near-vertical lines by length, and two small patches under the eyes where the view allows. A positive angle means the top of a line is further right. These measurements also respond to perspective, occlusion and head pose. The CSV includes sample locations for review. A blank reading means there was insufficient support for that measurement.

Compare with the [phone controls](FINDINGS.md#how-tilted-are-the-actual-phone-shots) by running `python scripts/alexlab/phone_roll.py --lab "$LAB"` after fetching all four [documented collections](phone_files.py) in `$LAB/library/comparisons`. This checks the 98 unique files against the public hashes and writes a CSV of absolute device angles and line angles. A missing value means the estimate was unavailable or excluded.

PE revisits the first two seeds. The earlier framing sentence mixes placing a person and leaning the camera. PE asks for each on its own. Its third condition describes a nearly upright door, window or machine edge, inspired by a [creator's camera angle example](https://note.com/hayami_ai/n/neeeeda8483c7). Compare all three with PA and PB at the same seed. A positive angle fits a clockwise lean. A moved head alone can also mean a different pose. For light, log turns separately, since [another creator's two-scene comparison](https://note.com/sakurano723/n/n8386915c2281) found clearer facial shading after a turn.

### Does the face reference bring its own light?

The [portrait exposure trial](portrait_exposure.py) uses the same Krea scenes, text, Alex crop, seeds and Light finish as the WQ plain controls. Change only the 640-pixel square Alex input to Klein. The stock ComfyUI colour-space node converts the input to linear light. Blending with black scales all three channels equally before the conversion back to sRGB. XP uses the original, half and a quarter. XPC separates a round trip with no exposure shift from a half-light treatment. These are input perturbations to test sensitivity, not a way to estimate scene illumination.

~~~sh
python scripts/alexlab/portrait_exposure.py --root "$LAB/local" --lab "$LAB" --batch XP --dry-run
~~~

Remove `--dry-run` to queue. Check that the hat shadow relative to the shoulder deepens in the sunset frame, that the leaves retain the warm light and that hair colour does not change more than the surrounding light suggests. Compare two seeds, before and after the Z redraw, and check if the control drifts from its earlier render.

## Inspect changed areas around visitors

The [timing experiment](scene_release.py) and [wording check](stair_people.py) use the same three private PNGs as New Take. The [selection experiment](visitor_trial.py) replaces the coarse rectangles with smaller choices. The room remains guided through step five outside black areas on the grid. Black areas use the three-step opening and then text alone. The masks are binary and are supplied directly at latent resolution. All regions share the last three steps.

ML uses hand-defined regions on the staircase only, with the same small area over the screenshot button in all masked versions. It needs no detector. Run MC first for exact controls. MP tests three sizes of automatically suggested selections on the plaza and beach. It needs the local image detector, the three extra scenes from the holdout trial and MX for comparison.

The detector can miss people and select inanimate objects. Keep the masks, keys and scene photos private. Set `LAB` to an isolated lab folder with the six original inputs already present in `local/input`. The two threshold passes in [people_masks.py](people_masks.py) use Torchvision 0.29.0, CPU only, one full view and four overlapping windows. A threshold of .50 applies to smaller detections on the whole crop, and .90 to the extra passes. Detections clipped at interior tile boundaries and those touching the top of the whole frame are excluded. Objects with heavy foreground overlap are excluded. Human review remains necessary.

```sh
python scripts/alexlab/visitor_trial.py --root "$LAB/local" --lab "$LAB" --batch ML --prepare
python scripts/alexlab/visitor_trial.py --root "$LAB/local" --lab "$LAB" --batch ML --dry-run
```

For MP only, obtain the [upstream checkpoint](https://download.pytorch.org/models/maskrcnn_resnet50_fpn_v2_coco-73cbd019.pth) in `$LAB/scratch/masks`. The script requires the full SHA-256 digest and uses the weights-only loader. Use the same memory limits as for other CPU checks. Retain the intermediate detector arrays to avoid repeating inference.

```sh
CUDA_VISIBLE_DEVICES="" python scripts/alexlab/people_masks.py --root "$LAB/local" --folder "$LAB/scratch/masks" --extract
python scripts/alexlab/visitor_trial.py --root "$LAB/local" --lab "$LAB" --batch MP --prepare
python scripts/alexlab/visitor_trial.py --root "$LAB/local" --lab "$LAB" --batch MP --dry-run
```

Remove `--dry-run` for one 18-frame batch. Use `--verify` after completion. For ML inspect whether the figure in red remains, whether the right screenshot arrow disappears and how the two pre-existing rail sections connect. For MP check both groups at the bar, people on the bridge, the shoulder, the crook of the elbow and abrupt changes at the roof.

## Open Alex Focus to compare an existing picture

[Alex Focus](alex-focus.json) is a separate workflow. It keeps the input dimensions and compares the modified result with the original on a slider. It needs no diffusion model. In a separate ComfyUI checkout use its Python environment with OpenCV DNN, NumPy, PyTorch, Transformers and Pillow installed. This was tested with ComfyUI 0.43.0. Use the same revision of the scene lock package if combining it with One Take. The installer refuses to overwrite different versions.

```bash
python scripts/alexlab/setup_focus.py "$COMFY"
python scripts/alexlab/setup_focus.py "$COMFY" --verify-only
```

For a headless checkout or a frontend without rgthree, add `--plain` to both commands. The installer verifies a repository sample portrait, the node package, two small ONNX files, three depth files and, when selected, the pinned comparer plugin. The detector finds a face box. No face embeddings are needed. The three sets of weights total about 120 MiB. A verified file in the correct location is reused.

1. Restart ComfyUI after installing and open **alex-focus**. Select a saved RGB frame. Start with a picture that has a single prominent subject and an overly sharp background.
2. Leave `pupil_mm` at **0** for no change. Try **1.25** for a close selfie and compare **2.4** for a wider shot. Larger values add more softness. This adds to existing blur, so leave a soft original at zero.
3. Keep `protect_hair` on at first. `original_texture` returns some of the fine variation that was removed in visually quiet areas. Its default of **0.65** is a test value. It adds no synthetic noise.
4. The slider starts on the result. Inspect the edges around the eyes, stray hair, fingers and objects behind them. Output goes to `AlexFocus/finish` with ComfyUI's normal sequence number. Inputs outside the expected size range, including sides above 4320 pixels, are rejected. The workflow processes one photo at a time. Ambiguous focus estimation normally passes the image through and prints the reason.

This is an experimental RGB adjustment, with no attempt to preserve EXIF, HDR gain maps, embedded colour profiles or alpha. Use a copy intended for posting. Keep the original file.

## Open Alex One Take

The [One Take workflow](alex-one-take.json) creates a single native frame with Krea 2 Turbo. It is an alternative to [New Take](new-take.json) and uses the experiments [RY and RZ](FINDINGS.md#two-fresh-seeds-and-the-cost-of-waiting). Leave saved production graphs alone. Use a fresh tab in the classic canvas. The top panel is the operator view.

1. Select the inspiration picture, adjust the 4∶5 crop and leave the request empty for another take. To request a specific change, describe the desired result in the box. A request replaces the instruction to keep clothing and accessories. The scene image may still dominate the text.
2. With None selected, describe the complete scene instead. If both fields are empty you get a bakery example. Turn off **Use Alex** for a control. Select a 1024 × 1024 portrait with the face near the centre, such as the supplied front portrait.
3. Keep the same seed while comparing. **Scene steps** only matters with both a picture and Alex. Three of eight steps use depth and the scene picture. The remaining five continue the same latent with the portrait, a second view of the scene in the vision encoder and the ReID adapter. Only the portrait supplies reference latents. Two can help when dark hair persists. Four sometimes restores camera angle and background details, but also more of the original appearance.
4. The comparison shows the post against the selected scene crop, or the post alone when there is no crop. The native PNG goes to `AlexOneTake/native` at 1088 × 1360 by default. The posting copy goes to `AlexOneTake/post` at 1080 × 1350. Choose the native file when inspecting surface texture. The 1024-wide option enlarges slightly for posting.

### One Take dependencies

For a fresh, **separate** ComfyUI 0.43 checkout with its Python dependencies installed, the simplest route is [setup_one.py](setup_one.py). It adds the two project nodes, the 1024 px Alex portrait, four pinned plugins and the workflow under `user/default/workflows`. It loads eight files listed in [the model manifest](assets.json), about 23.46 GB combined if none are present. Files that pass the hash checks are reused. A conflicting local file stops the install. Keep a working installation in its own folder. The script does not install ComfyUI, change its environment, start a server or provision a GPU.

~~~sh
# Run in the research checkout with the desired ComfyUI path set.
python3 scripts/alexlab/setup_one.py "$COMFY"
python3 scripts/alexlab/setup_one.py "$COMFY" --verify-only
~~~

The second command is offline. To install without the slider, pass `--no-comparer` to both commands. The installer fetches GitHub archives at the four revisions in the script and checks the selected uncompressed files before installing. For an offline install, use `--archives "$folder"` with the four archives named `ostris_edit.tar.gz`, `comfyui-krea2-controlnet.tar.gz`, `comfyui-krea2edit.tar.gz` and `rgthree-comfy.tar.gz`, and put all eight files under the checkout's models tree first. Git LFS must have materialized the portrait in the research checkout. This installs only the experimental workflow. Private reference photos and past output images stay outside Git.

Use the two [project nodes](../../custom_nodes) and the [depth plugin](https://github.com/facok/comfyui-krea2-controlnet/tree/79ebfd3bd80d2180b334dd7ce57f3c9ddaa0848f), [Krea2 Edit](https://github.com/lbouaraba/comfyui-krea2edit) 2.0.0, [Ostris Edit](https://github.com/ostris/ComfyUI-Krea2-Ostris-Edit) and [rgthree](https://github.com/rgthree/rgthree-comfy). The graph uses the [ReID adapter](https://huggingface.co/yijunwang2/krea2-reid) and [Patil depth adapter](https://huggingface.co/Patil/Krea-2-depth-controlnet) on separate model branches. Use the Qwen3 VL **4B BF16** text encoder with vision weights. The local depth node runs [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) on the CPU with Transformers. The pinned small model and two JSON files must live under the actual ComfyUI models directory in `alexlab/dpt`. No caption generation, external API, person-specific LoRA, second render, sharpening, grade or background blur filter is used here.

If you already maintain the plugins, these individual commands can stage the models, portrait or optional plain graph.

~~~sh
# Set COMFY to the intended ComfyUI checkout. Use the environment that runs it.
python3 scripts/alexlab/assets.py --models "$COMFY/models" turbo krea_text_bf16 krea_vae reid depth_krea dav2 dav2_cfg dav2_pp
cp -n assets/persona_refs/persona_front_neutral.png "$COMFY/input/"
python3 scripts/alexlab/one_take.py --schema scripts/alexlab/one_take_nodes.json --no-comparer --out /tmp/one-take-plain.json
~~~

The last command builds an optional version with the posting node in place of the comparison. The normal workflow is already checked in. Rebuild it with the same command minus `--no-comparer`. Use `--server "$url"` instead of `--schema` to validate against a running local catalogue. The research runs used ComfyUI 0.43 with node caching disabled. Initial study and known limitations are in [Findings](FINDINGS.md).

### Recheck the One Take interface

Use the isolated local ComfyUI server with `--cache-none` for the experiment. Import `alex-one-take.json`, keep its controls at their saved values and export the API graph from a fresh tab for each of the three named lab scenes and for None. Use `alexlab_beach.png`, `alexlab_plaza.png`, `alexlab_stairs.png` and the empty selector respectively. Save the output mapping from `app.graphToPrompt()` under `$lab/meta/export-one-{beach,plaza,stairs,generic}.json`. The trials reject an unrelated graph and keep the exported crop. The bounded runner replaces the save and preview outputs for file verification.

~~~sh
one=(--root "$lab/local" --lab "$lab")
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OU --cooldown 35 --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OS --suite selfie --cooldown 35 --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OT --suite control --cooldown 35 --dry-run
python3 scripts/alexlab/scene_detail.py "${one[@]}" --batch OE --suite resolution --dry-run
python3 scripts/alexlab/scene_detail.py "${one[@]}" --batch OH --suite hair --dry-run
python3 scripts/alexlab/scene_detail.py "${one[@]}" --batch OW --suite words --dry-run
python3 scripts/alexlab/scene_detail.py "${one[@]}" --batch OF --suite grid --dry-run
python3 scripts/alexlab/scene_detail.py "${one[@]}" --batch PG --suite project --dry-run
~~~

PG tests [a reported change to wardrobe adherence](https://note.com/abechin_t/n/n5c5efada5755). The original post tried a RAW projector adapter and a realism adapter together. PG uses only the [matching Turbo projector](https://huggingface.co/Beinsezii/Krea-2-Turbo-Projector-Scale-LoRA-Diffusers), saved as `loras/smallproject_turbo.safetensors` by assets.py. At 268 bytes this is an unusually small adapter. The downloaded rank-one A matrix exactly matched all 12 entries of Turbo FP8's BF16 projector when read as floats. The B scalar was 100. At 0.05 the resulting matrix is approximately six times the original after rounding. The [RAW version](https://huggingface.co/Beinsezii/Krea-2-Raw-Projector-Scale-LoRA-Diffusers) matches RAW's values, with several small differences from Turbo.

The [implementation](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/ldm/krea2/model.py) mixes twelve layers before two more blocks with normalization and residual connections. The mixed sequence includes **both image and text tokens** in these runs. A sixfold multiplier on that weight has no simple correspondence to prompt importance. Test 1×, 2× and 6× at the opening, 6× later, and 6× and 11× throughout. The test keeps depth, the portrait and all eight sampling steps unchanged. Check whether a change of colour reaches the hem, whether glasses actually disappear and how much the rest of the picture moves. Check logs for a skipped projector key before interpreting any difference.

OF only varies the opening scene's long-edge cap. For a 4∶5 input larger than 640 px, caps of 160, 320, 480 and 640 give exact 4∶5 grids with 20, 80, 180 and 320 visual tokens. The 240 and 256 controls both yield 192 × 256 (48 tokens), with slightly different pixels from the resampling. This last pair tests sensitivity at the same token count. Across different grid sizes, sampling detail, geometry and token count can all vary. These calculations are for the Qwen3-VL patch and merge sizes in the [pinned ComfyUI encoder](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy/text_encoders/qwen3vl.py) and [its image processor](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy/text_encoders/qwen_vl.py).

Remove `--dry-run` to submit **one** batch to the local foreground server. After OU use `python3 scripts/alexlab/check_one.py "${one[@]}" --batch OU --compare RZ --out "$lab/one-OU.csv"`. Omit the comparison argument unless the matching earlier trial is available. The pixel audit also needs the three independently prepared depth maps from the DP procedure. Use `--suite selfie` for OS and `--suite control` for OT. These use the same bakery words as SF, changing the text encoder to BF16. OS adds the Alex picture and a short instruction identifying its role.

In OE and OH the 2 × 2 comparison varies only the information in the two scene pictures. The early path sees up to 1145 or 256 pixels on the long side. Later, the other encoder already limits area to 384² at input. A second 256-pixel cap reduces this further. Depth, portrait, timing and seed stay fixed. A 128-pixel control tests more reduction in OE. The final diagnostic that drops the late scene picture also changes the wording to avoid a dangling picture number. OH holds the request empty and includes two more explicit hair instructions. OW tests instructions for the foreground garment or visible eyes. None of these experiments changes the saved defaults.

### Compare partial predictions before decoding

These are controlled tests using the browser exports above. The three region layouts in [region_trial.py](region_trial.py) refer to those crops only. They are coarse unions of boxes on a 136 × 170 latent grid. Use the same input crops, seed and 1088 × 1360 output dimensions. ComfyUI's [LatentCompositeMasked](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy_extras/nodes_mask.py) combines two branches once, before the final five steps. Both branches share the seed, Euler schedule, size and depth calculation. The grid stays put. There is one final decode and no reference pixels are pasted over it.

~~~sh
python3 scripts/alexlab/region_trial.py "${one[@]}" --batch LM --suite change --dry-run
python3 scripts/alexlab/region_trial.py "${one[@]}" --batch LPK --suite keep --dry-run
python3 scripts/alexlab/region_trial.py "${one[@]}" --batch LH --suite face --dry-run
~~~

* **LM and LPK** combine a blank request with a complete photo and an edit request with a smaller photo for the first three steps. The region chooses the latter. In LM the final five steps get the edit instruction. In LPK they get the original preservation instruction. Check LM all against OE early, LPK zero against OH full, and the same settings across LM and LPK. Delay shares the first step before branching.
* **LH** holds the first two steps fixed and varies only where Alex enters at the third. Compare zero to RZ both3 and all to RZ both2, allowing for the extra sampler boundary. Reverse applies the earlier Alex step to the surroundings. The half control averages the branches everywhere. Small and room select a positional head window with zero or five percentage points of margin.

The [PersonaHOI paper](https://openaccess.thecvf.com/content/CVPR2025/papers/Hu_PersonaHOI_Effortlessly_Improving_Face_Personalization_in_Human-Object_Interaction_Generation_CVPR_2025_paper.pdf) motivates separating identity and action during generation. [DiffEdit](https://arxiv.org/abs/2210.11427) uses differences between two conditioned predictions to find a region. Our masks are fixed before the test. This is a separate experiment on Krea. Inspect the mask boundary, clothing length, other people and original lighting before calling an edit local.

After running OH, compare each edit to a higher-detail blank control and, where possible, to the blank run with the same two resolution settings.

~~~sh
python3 scripts/alexlab/interference.py "$lab" OE --out "$lab/interference-OE.csv"
~~~

Add OW, OF, LM or LPK after OE if available. Rows marked `matched` have the corresponding OH resolution in both phases. They are paired outcomes for the request field, including changes to the automatic wording. The regional blends have no direct matched-resolution control. Distant regions can include hair or other parts of the subject. Hue tests use narrow HSV ranges that also respond to objects, shadows and signs. Inspect the complete frames.

### Six more compositions

[Stress trial](stress_trial.py) holds out a new seed, 900127. Its reference photos are explicitly synthetic, from the earlier L, AW and SF problems. Each is the fixed scene file before any Alex finish. They challenge a different part of the workflow. The awkward hand position and other imperfections in a source image must be distinguished from errors introduced by the new graph.

| Scene | Check before looking at settings |
|---|---|
| Boarding | A person with a blue jacket at the bus, another waiting. Check for identical heads and for an extra person instead of a reflection. |
| Laugh | Eyes and mouth in mid-laugh, mug held in both hands, a visible bulb and light from the left. |
| Door | Contact between a hand and the door handle, bag under the other arm, dark interior against a bright street. |
| Fruit | Gaze toward the fruit, arm reaching out, paper bag in the opposite hand. |
| Shoulder | Back towards the camera, turned chin and head close to the left edge. |
| Up | Low viewpoint, chin, ceiling panels and the edge of the frame. Check for an extra phone. |

~~~sh
python3 scripts/alexlab/stress_trial.py "${one[@]}" --batch XA --suite blank --stage --dry-run
python3 scripts/alexlab/stress_trial.py "${one[@]}" --batch XB --suite action --dry-run
python3 scripts/alexlab/stress_trial.py "${one[@]}" --batch XC --suite window --dry-run
python3 scripts/alexlab/stress_trial.py "${one[@]}" --batch XD --suite repeat --dry-run
~~~

`--stage` copies six checked PNG files into the study input directory, even with `--dry-run`. Use `--use-replays` to allow a local reproduction that still matches its own manifest. XA compares scene only, three steps before Alex and two steps before Alex. XB repeats the three-step opening, adds a target instruction in the last five steps only, then uses it in both phases. The wording combines the desired gesture and setting. These images can expose mistakes. They cannot validate generalisation to previously unseen phone photographs.

XC tests two equal-duration opportunities for the portrait, steps 4–5 and 7–8. Other steps use the unmodified depth and scene path. The control splits the original 4–8 portrait segment into two calls with the same model. It must reproduce XA before interpreting a change. The three jobs use the same noise seed and never start a second noise draw. [IdGlow, section 4.4](https://arxiv.org/abs/2603.00607) compares time windows for a **training loss** on another task. This test changes the inputs at inference. The difference matters. Under [the simple schedule](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy/samplers.py) with [Krea 2's shift](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy/supported_models.py), the eight approximate noise levels start at 1.000, .957, .905, .840, .760, .655, .513 and .311. Two steps near the end cover a much larger change in noise level.

~~~sh
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch XA --suite stress_blank --out "$lab/one-XA.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch XB --suite stress_action --compare XA --out "$lab/one-XB.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch XC --suite stress_window --compare XA --out "$lab/one-XC.csv"
~~~

For these synthetic tests the landmark reports keep smile, jaw, blink and squint coefficients separate. Averages across the two sides can conceal a wink. Crops of the same image are a robustness check. Look at the eyes and mouth in the actual frame before interpreting a coefficient.

For the close selfie follow-up, run `python3 scripts/alexlab/face_view.py "$lab" SF XA XB XC --out "$lab/view-camera1.csv"` in the same MediaPipe environment. It uses generated scene files, the pinned face task and existing foreground detection files. No recognition embeddings are calculated. The earlier motion report preserves its original margins for replication. Those can coincide on a head that fills the image. This projection check uses distinct nested squares whenever a full box can fit. Fewer than two usable crops gives no estimate. The near-front flag requires absolute horizontal turn at most 15 degrees. Report turn, eye span as a fraction of image width and the nose projection together. YuNet measures from different eye and mouth landmarks. Treat disagreement as uncertainty.

XD repeats the **exact** three XB requests at seeds 900253 and 900437 on the kitchen laugh, the shoulder selfie and the view from below. The selection follows human comments on the first comparison. The scenes are therefore familiar, but both seeds were chosen before examining the follow-up. For the kitchen, check teeth, jaw and lids together. For the shoulder selfie, compare head turn, shoulder filling the bottom, head size and menu lettering. For the low view, check chin, nostrils, ceiling and apparent distance. Use `--suite stress_repeat` in check_one.py.

### Can the scene supply the missing words?

XB can change the expression by describing it. The user should be able to leave the request empty. [PsyPhys-Bench](https://arxiv.org/abs/2612.13820) reported stronger performance on eyelids than on detailed gaze for other Qwen3-VL sizes. [The hand bias experiment](https://arxiv.org/abs/2612.04780) showed that a model can name a held object that the person is looking away from. These are reasons to ask about visible details and accept uncertain responses.

The [question trial](cue_trial.py) records tentative visual labels before querying the encoder. It uses 18 generated source images from five earlier experiments. Three of the kitchen examples share the same composition and some pictures are particularly easy. The selection includes four obvious low angles, deliberately excludes hard-to-judge angles, and contains only one visible phone. These are checks on this set with unknowns excluded. They cannot establish accuracy on unrelated images. In particular these labels record head direction relative to the viewer, not what the person is looking at. The two prose questions also need direct inspection.

~~~sh
python3 scripts/alexlab/cue_trial.py "${one[@]}" --batch QA --dry-run
~~~

This command verifies the earlier scene files, stages them in the study server's input folder and checks the crop for each. Remove `--dry-run` to run five full-frame questions with fixed answers, three repeated on a 448 px face crop, an action description and a head description. The 4B BF16 encoder uses deterministic decoding. The runner writes its text under `meta/captions/QA` and creates `cues-QA.csv` once. To reconstruct a missing table from saved answers, use `--report` with that batch. The report checks graph equality, metadata, source paths and digests before counting a response. Unsure and invalid responses both count against the number correct on labelled items.

### Prompt-only camera experiment

The two prompts that elicited specific positive feedback describe a ceiling seen from below and a look back over a shoulder. SF used Turbo without Alex and an FP8 text encoder. OS uses the same descriptions and seeds with the One Take Alex path and BF16 encoder. OT checks BF16 with Alex off. OX and OP isolate the effect of delaying the entire portrait path in the two descriptions. The change includes the edit adapter, image conditioning and short instruction. It cannot isolate just one of these.

~~~sh
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OT --suite control --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OX --suite split --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OP --suite timing --dry-run
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OX --suite split --compare OS --out "$lab/one-OX.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OP --suite timing --compare OT --out "$lab/one-OP.csv"
~~~

Use the original six prompts for both OS and OT, and remove the three preview flags to execute the new batches after verification. OX compares all eight portrait steps against starting after two or four text steps. OP compares a text-only control against starting after one or three. Each control includes the step-two split with one noise draw. Compare the same split at the same seed first. Inspect the neck and shoulders, a visible second phone, the crop, ceiling location, upper body twist and background writing. A projected nose point measures apparent geometry. It cannot certify the capture position. See a [Krea user's low-angle tests](https://note.com/veluna/n/nfe0d08c5d929) and [reports of identity and angle conflicts](https://www.reddit.com/r/StableDiffusion/comments/1tdi287/which_model_is_best_for_image_editing_maintaining/).

#### Which portrait input pulls the camera around?

The [ReID inference code](https://huggingface.co/yijunwang2/krea2-reid/blob/main/pipeline.py) has a switch named `encode_reference_in_prompt`. The two relevant inputs in [the ComfyUI implementation](https://github.com/ostris/ComfyUI-Krea2-Ostris-Edit/blob/7756566160c4a1b24bb1bd9f0ff3ced1a83d7547/nodes.py) are the portrait in the vision prompt and the VAE reference latent. Test the same two angles over three seeds, eight steps with no sampler split. None of the runs uses an inspiration image. The sole photograph is the fictional Alex portrait, except where omitted.

~~~sh
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OC --suite paths --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OI --suite paths_other --dry-run
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OC --suite paths --compare OS --out "$lab/one-OC.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OI --suite paths_other --compare OT --out "$lab/one-OI.csv"
~~~

| Route | Request prefix | Portrait in vision prompt | Portrait in VAE | ReID |
|---|---|---|---|---|
| OC standard, expected OS | Yes | Yes | Yes | Yes |
| OC direct | No | Yes | Yes | Yes |
| OC latent | No | No | Yes | Yes |
| OI vision | No | Yes | No | Yes |
| OI patch | No | No | No | Yes |
| OI bare, expected OT | No | No | No | No |

Use the direct version against standard for the prefix. Compare direct with latent for the contribution of the vision input including its Picture marker. Adding the VAE portrait also activates the cached reference attention path. Without it, the edit patch calls the model's original forward function. The last two controls have no Alex image and are excluded from likeness measurements. The two middle OI conditions are diagnostic. Only the standard route follows the [author's two-input convention](https://huggingface.co/yijunwang2/krea2-reid/discussions/1) with the identity instruction used in One Take. The author's ComfyUI backbone is INT8 ConvRot. The experiments here use FP8-scaled Turbo throughout.

#### Can part of the first step keep both the face and the pose?

OQ and OY use the two bakery requests without a scene photo. They compute the first Euler step twice from identical noise, once with the portrait, once using just the scene description. A constant weight over the entire latent combines these predictions. The remaining seven steps use Alex. This costs an extra model evaluation. There is one final decode and no feather edge. The fraction concerns the very first prediction. It does **not** specify a percentage match to a person.

~~~sh
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OQ --suite first --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OY --suite fraction --dry-run
python3 scripts/alexlab/one_trial.py "${one[@]}" --batch OJ --suite bracket --dry-run
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OQ --suite first --compare OT --out "$lab/one-OQ.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OY --suite fraction --compare OP --out "$lab/one-OY.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch OJ --suite bracket --compare OQ --out "$lab/one-OJ.csv"
~~~

OQ has one step of plain text followed by seven more with plain text as the no-portrait control. Its other runs test 50% and 100% portrait in step one. OY adds 0%, 25% and 75%. Compare zero to OP one, which skips the uniform-weight calculation. Both zero and one should give identical pixels. Compare full to OS separately because that comparison also removes a sampling boundary. Inspect head turn, shoulder position, framing, stray phones, a duplicate subject and the strength of the perspective. Keep the low view separate from the shoulder turn.

OJ checks the 100% endpoint against an ordinary portrait step using the same break after step one. The other weights in this batch are 12.5% and 37.5%. These were chosen **after** viewing the shoulder poses at 0, 25 and 50%. All three batches use the six plain OQ controls when measuring the face. Keep the two requested shots separate and use fresh seeds to confirm any apparent transition.

#### Try the viewpoint again on fresh seeds and in other locations

The [held-out trials](street_trial.py) keep the first two sentences from each bakery request. TV uses the shoulder instruction at a tram stop at dusk and a crossing in the sun. TW uses the low angle at a garage and in a record store. The three seeds 706134, 706201 and 706239 differ from the bakery set. Evaluate the requested view first, then any extra phone, body direction, consistency with the setting and likeness. Each combination tries 0, 25 and 50% portrait on step one. Check whether 25% still produces a turn with the back visible. Check the nose and chin separately for a low view.

TS uses those same three seeds at a courtyard, at a marina and outside a cafe. Each frame should include shoes, hard sun from the left and a nearby object. Compare the short wording to a second which also specifies consistent light on the clothes and a rightward cast shadow with the foot as its origin. These are normal eight-step One Take renders with Alex on and no scene photo. Check the contact, direction and softness along each cast shadow. Record an obscured or off-frame trace separately from an absent shadow. Avoid assuming that a change in shadow contour alone is an improvement.

~~~sh
python3 scripts/alexlab/street_trial.py "${one[@]}" --batch TV --dry-run
python3 scripts/alexlab/street_trial.py "${one[@]}" --batch TC --dry-run
python3 scripts/alexlab/street_trial.py "${one[@]}" --batch TY --dry-run
python3 scripts/alexlab/street_trial.py "${one[@]}" --batch TW --dry-run
python3 scripts/alexlab/street_trial.py "${one[@]}" --batch TS --dry-run
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch TV --suite street_shoulders --out "$lab/one-TV.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch TC --suite street_holder --compare TV --out "$lab/one-TC.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch TY --suite street_repeat --compare TV --out "$lab/one-TY.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch TW --suite street_chin --out "$lab/one-TW.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch TS --suite street_sun --out "$lab/one-TS.csv"
python3 scripts/alexlab/phone_files.py "$lab/library/comparisons" --shadows --verify-only
~~~

TC and TY explore the two kinds of photo the reviewer picked on the tram platform. TC uses 25% portrait influence on step one and TY uses 50%. Both reuse the three TV seeds, so they are exploratory follow-ups. Six plain controls in each should recover the corresponding TV pixels. In the friend version, replace the selfie label with a friend behind the subject. In the arm version, keep the selfie label and add a single clause describing a reaching arm. Leave all other words alone. Track the view of her back, which shoulder is close, reach from that shoulder into a lower corner, a phone in view, extra hands and whether any action conflicts with the camera position. Rate the photographer as friend, selfie or unclear before revealing the instruction. A [study of actual profile photos](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2017.00188/full) found that viewers sometimes remembered both kinds despite seeing only one. Its question involved profile recall, so the study supplies no baseline for accuracy in this test.

For the [separate photographic examples](camera_shadows.json), omit `--verify-only` on first use to fetch public originals. The file records authors, licence links, hashes and source pages. Search results include a mix of subjects, cameras and lighting. Some do not contain a measurable shadow or come from artificial lighting. Only use visually checked portions for the direct-sun comparison. Keep original files and EXIF local. None are prompts or input to the image model.

#### Measure a cast shadow on one surface

[The fixed line list](shade_lines.json) covers eight public phone files, the plaza source and four different saved versions, plus six TS shots. It records both useful stretches and difficult ones over grass or cobbles. Keep the 34 [camera sources](camera_shadows.json) separate from the generation inputs. Only the eight selected photos have line measurements.

~~~sh
python3 scripts/alexlab/shadow_line.py "$lab" --out "$lab/shade-ground.csv"
python3 scripts/alexlab/shadow_display.py "$lab" --out "$lab/display-shade.csv"
~~~

Both require the files named in the list. To repeat just the camera tests, pass `--traces` with a copy of the JSON array retaining only items with a `phone` key. The code checks file hashes before taking measurements. Choose the surface and line segment by looking at the picture, before scoring it. Stay on a single material and away from grout or shoes. The last field after the brighter direction is an optional sampling radius in pixels. The annotated endpoints describe the approximate centre of the transition. They are in the oriented photo with its longer side scaled to 1350 pixels.

[The measurement](shadow_line.py) crosses the boundary on the original rows or columns of this grid. It uses display luma, rejects weak, textured, reversing or misplaced transitions and measures distance normal to the annotated edge. Require twelve valid crossings and at least 60% of the segment. The central 30–70% width and wider 20–80% width use linear interpolation between neighbouring pixel centres. A width below one only describes an abrupt transition on this grid. It does not resolve a physical distance smaller than a pixel. The estimate of blue relative to red is also in display values.

[The viewing check](shadow_display.py) compares radii of 12 and 21 pixels, JPEG quality 88 with 4:2:0 sampling, a 1080-pixel long side, and a 675-pixel long side both before and after JPEG. Those are local stress tests. No social platform's compression pipeline is assumed. The summary retains lines accepted at original size, lists any further failures and counts each photograph once. Each photo contributes the median of its accepted segments. Check segment labels and subject distance before comparing groups.

#### Isolate the source of a dark ground shadow

The [daylight tests](daylight_trial.py) start from all four fresh One Take browser exports and the same portrait directory. The supplied scene sets the camera view. UE uses the plaza and all three existing seeds. Compare the picture with depth off, at 0.5 and at 1.0, then the same depth-1.0 run split after step three. At that split replace the final five steps with the portrait path, first unchanged and then with a direction cue on both sides. A difference between the two depth-1.0 runs measures the effect of introducing another sampler boundary. Compare the split with its Alex counterpart to measure the bundled change of model, prompts and references.

UL describes the shadow in the opening, in the last five steps, or in both. Compare the direction instruction with a description of lit and shaded tile. Use UE as the blank and direction controls. In each picture first check for the two shoes, their contact with the ground, the side the shadows fall on and whether this matches nearby people and objects. Compare tone only where the same surface spans the boundary.

UR and UV repeat the three scenes at seeds 13042024 and 31102025. UR holds the photos fixed and changes just the ReID adapter multiplier. UV holds it at 1 and changes the supplied portrait. These portraits differ in expression, background, clothing and light. The experiment cannot isolate the effect of head turn itself. Each batch repeats the six standard RZ three-step poses and should reproduce them exactly on the same machine. A comparison with RZ is also available for two UE cases. Each run writes an independent directory. Avoid starting another job on this server while one is running.

~~~sh
python3 scripts/alexlab/daylight_trial.py "${one[@]}" --batch UE --dry-run
python3 scripts/alexlab/daylight_trial.py "${one[@]}" --batch UL --dry-run
python3 scripts/alexlab/daylight_trial.py "${one[@]}" --batch UR --dry-run
python3 scripts/alexlab/daylight_trial.py "${one[@]}" --batch UV --dry-run
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch UE --suite plaza_ground --compare RZ --out "$lab/one-UE.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch UL --suite plaza_wording --out "$lab/one-UL.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch UR --suite plaza_weight --compare RZ --out "$lab/one-UR.csv"
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch UV --suite plaza_expression --compare RZ --out "$lab/one-UV.csv"
~~~

Remove `--dry-run` from a trial command to render it. For UE, mark scene, colour, half and break3 as controls. Review other results before including a face comparison. A portrait similarity score is only a comparison to the other synthetic candidates.

Generate a pose CSV in the MediaPipe environment for each batch, then join the native landmarks to the posting-size colour measurements. The original plaza crop is a fixed control. Inspect the two upper corners and lower band and check that each still contains the expected material. Small objects, railings and dark shoes contribute to these measurements.

~~~sh
python3 scripts/alexlab/pose_check.py "$lab" UE --out "$lab/pose-UE.csv"
python3 scripts/alexlab/plaza_compare.py "$lab" UE --out "$lab/plaza-UE.csv"
~~~

UT checks the timing of the depth signal. All six versions keep the same words and first photograph for three steps, then use Alex for the remaining five. Compare depth for zero, one, two or three opening steps. The other two cases keep depth for all three and repeat the extra sampler boundary at step one or two. Compare the early releases with the controls at their respective boundaries. The [community example](https://www.reddit.com/r/comfyui/comments/1pr41uz/) uses a similar split on Z-Image. Our test uses Krea, the same daylight scene and the same three seeds as UE. Check the base frame against the corresponding UE Alex case and the other two against RZ. Review each face before measuring it.

~~~sh
python3 scripts/alexlab/daylight_trial.py "${one[@]}" --batch UT --dry-run
python3 scripts/alexlab/check_one.py --root "$lab/local" --lab "$lab" --batch UT --suite plaza_release --compare RZ --out "$lab/one-UT.csv"
python3 scripts/alexlab/pose_check.py "$lab" UT --out "$lab/pose-UT.csv"
python3 scripts/alexlab/plaza_compare.py "$lab" UE UT --out "$lab/plaza-UE-UT.csv"
~~~

#### Compare a generated face with its same-seed control

[Camera change](camera_change.py) covers only those two synthetic bakery requests. Run `face_view.py` with `--out "$lab/view-BATCH.csv"` for each input batch. Inspect each frame before recording `labels-BATCH.csv` in the [manual portrait check](portrait_order.py) format. Use `control` for OP text, OQ plain, OI patch and OI bare. OT instead needs only the independent control check below. Never substitute someone else's photo.

In `camera-controls.csv` use the four columns `batch,case,sha256,single`. For each of the six OT ceiling and shoulder controls, the six OP text controls, six OQ plain controls and the twelve OI controls, check for one clear subject and supply the hash of the verified scene PNG and `yes`. Only the groups required for the selected test are necessary. If a control fails review, omit that test. Use the same six disjoint synthetic validation images as for the other Alex comparisons.

~~~sh
python3 scripts/alexlab/camera_change.py "$lab" OS --root "$lab/local" --reserve "$reserve" --controls "$lab/camera-controls.csv" --out "$lab/camera-OS.csv"
~~~

For timing use `OX OP` in place of OS with an unused output name. For the input comparison use `OC OI`. OT is the no-portrait comparison for a single sampler. OP text is the no-portrait comparison for split sampling. At openings other than two steps the split point itself changes. The script rechecks the planned jobs, PNGs, prompt hashes, camera table and controls before computing any similarity. The separate no-Alex baseline can resemble Alex by chance. Compare the difference in the two medians as well as how closely each generated face resembles its control. A pose change can affect both quantities. Never turn these values into a pass threshold.

### Expression generalization

The [source-free set](moments.py) uses three new everyday settings, each with a short action description and a version spelling out visible features. All six repeat seeds 27012026, 13042024 and 31102025. All are fictional adults. The camera, clothing and light words stay fixed within a pair. This is separate from the 180-question audit. In the diner look for the open jaw, teeth, cheek lift and squeezed eyelids. On the platform look for a small round opening while speaking. On the steps check the smile and sunglasses together. In all three review mouth shape, eye asymmetry, duplicated teeth and any distant people. Label the actual rendered state before evaluating a caption. A requested state is never a reference label.

~~~sh
python3 scripts/alexlab/moments.py "${one[@]}" --batch MK --suite krea --dry-run
python3 scripts/alexlab/moments.py "${one[@]}" --batch MZ --suite z --dry-run
python3 scripts/alexlab/moments.py "${one[@]}" --batch MA --suite alex --dry-run
python3 scripts/alexlab/check_one.py "${one[@]}" --batch MK --suite moment_krea --out "$lab/one-MK.csv"
~~~

After checking paths remove the preview flags one batch at a time. The other audit names are `moment_z` and `moment_alex`. Krea uses the BF16 encoder and eight Euler steps. MA invokes the One Take route that sees the Alex portrait and a short prefix. MZ runs Z-Image Turbo with eight RES multistep steps and shift 3. This compares **recipes**. Seeds in different model families do not imply equal sampling noise or the same person. All three save 1088 × 1360 native RGB and 1080 × 1350 post PNGs.

Compare [Every Smile is Unique](https://arxiv.org/abs/1802.01873), the [expression test on four models](https://www.reddit.com/r/StableDiffusion/comments/1ug5d91/flux2_zimage_krea2_ideogram4_face_expressions/) and [a creator's limited smile edits](https://note.com/ai_portrait_lab/n/nb45ff4b9fc78). A smile, a laugh and a word in progress can share some cues. Inspect each feature and each setting separately.

## Open New Take

The [separate research graph](new-take.json) has a 4∶5 photo crop, a request box, two seeds, a first-take preview, two optional finishing steps and an image comparison. It is an experiment on ComfyUI 0.43.0. It has no dependency on Ollama. The earlier saved workflow is unchanged.

1. Select the inspiration photo. Leave the request blank for the scene experiment. Add a change to the request if needed. With no photo the field is the full scene. A blank field and no photo gives a bakery example.
2. The guidance number controls how many of eight steps use the photograph. Five is the first value to compare. Try four for a screenshot that also copies interface elements. This is a timing control. It does not specify a similarity percentage.
3. Check the first take before enabling Alex. The identity pass uses a separate portrait with an initial crop for the included 1024 × 1024 front view. A replacement portrait may need a different crop. Accessories can be described automatically or overridden in the details field. Explicit details replace the automatic outfit description.
4. The optional Z-Image pass changes face detail and can change identity. It defaults to off. With Alex off the graph uses the first scene directly. The shadow lift and edge treatment also default to off.
5. The first take, native composite and 1080 × 1350 post are saved in `AlexLabTake`. The default scene is 1088 × 1360. The posting size is an enlargement for the optional 1024 × 1280 scene size. The identity editor works at 1088 × 1360, even when the scene size is changed.

Install the project's optional reference and scene lock nodes with their face detection and segmentation weights, Krea2 Edit, and rgthree-comfy. Stage `assets/persona_refs/persona_front_neutral.png` in the input directory under the same name. The model names are in the workflow. ComfyUI may validate the models of disabled branches before running. For installations without rgthree, generate the plain preview variant.

```sh
python3 scripts/alexlab/take_ui.py --schema scripts/alexlab/take_nodes.json --no-comparer --out /tmp/new-take-plain.json
```

For browser replay, generate one UI file per test scene with `--scene beach`, `--scene stairs`, `--scene plaza` and one without the flag. After loading each fresh file in ComfyUI and waiting for the crop to populate, save the API output of `app.graphToPrompt()` under `$lab/meta/export-take-{scene}.json`. Use `generic` as the fourth name. The [bounded runner](take_trial.py) verifies the browser graph, keeps the actual crop and saves additional stages for measurement.

```sh
python3 scripts/alexlab/take_trial.py --lab "$lab" --root "$lab/local" --batch TB \
  --suite check --scenes beach stairs plaza generic --cooldown 35 --dry-run
```

### New Take with depth

[Open the separate depth workflow](new-take-depth.json) in ComfyUI. Install the New Take nodes above with the current version of `as_inf_scene_lock`, the [depth adapter nodes](https://github.com/facok/comfyui-krea2-controlnet/tree/79ebfd3bd80d2180b334dd7ce57f3c9ddaa0848f) and the four local assets in the [depth instructions](#use-distances-instead-of-the-original-photograph). Use the main ComfyUI models folder for the three files in `alexlab/dpt`. Transformers loads them locally on CPU. Keep the 1024 px neutral portrait in the input folder. The graph uses the same optional identity finish and comparison as New Take. Files go to `AlexLabDepth`.

* With a reference, the crop goes to the vision encoder. The other branch estimates relative depth from the same crop and uses the result to guide the shape of the scene. The sampler starts with noise. There is no aligned or offset copy of the photo in the diffusion canvas.
* Start with **new take**, blank request, strength 1 and 8 steps. This reproduces the short DV instruction. With **request alone**, Krea gets just the request, or an empty string if the box is empty. With no photo both choices use the full scene description or the built-in bakery example.
* **Depth steps** chooses how early to drop the constraint. Two holds the main outline fairly well in the first tests but can change the gaze or hands. Eight runs a single uninterrupted pass. The photo in the vision encoder stays active for all eight steps.
* The eyewear check reads the generated first take. It can preserve a mistake from that take. Check that preview first. Z-Image, shadow lift and edge adjustments default to off.

To reproduce the browser check, generate the four UI files as above with the extra options `--depth --subject 'check eyewear'` and this schema. Name the exports `export-depth-{scene}.json`. Keep the original DV controls for the pixel audit. Run the jobs without `--dry-run` after inspecting the plans.

~~~sh
python3 scripts/alexlab/take_ui.py --depth --subject 'check eyewear' --schema scripts/alexlab/depth_nodes.json --out /tmp/verify-depth.json
python3 scripts/alexlab/take_trial.py --lab "$lab" --root "$lab/local" --batch DI --suite depth --scenes beach stairs plaza generic --cooldown 35 --dry-run
python3 scripts/alexlab/take_trial.py --lab "$lab" --root "$lab/local" --batch DQ --suite change --scenes beach stairs plaza generic --cooldown 35 --dry-run
python scripts/alexlab/check_take.py "$lab" DI --inputs "$lab/local/input" --compare DV --out "$lab/take-DI.csv"
python scripts/alexlab/check_take.py "$lab" DQ --inputs "$lab/local/input" --out "$lab/take-DQ.csv"
~~~

The check verifies the input hashes, graph, saved files, scaled photograph, depth map, exact native pixels outside the edit, and the Lanczos copy at 1080 × 1350. The optional comparison also requires all unmodified photo cases to reproduce the standalone DV first take. Changing the hardware, weights or kernels can break an exact replay. Run this with the default shade and edge controls off.

## Open the separate identity editor

[Klein finish](klein-finish.json) is a native ComfyUI second pass. This uses the K second_crop design. It does not create a new setting or new background people by itself. Use a generated first render, with the outfit and overall composition already in place.

1. Choose a 4∶5 first render in the left input. The workflow expects first_render.png until you select one.
2. Select [the 1024 px neutral portrait](../../assets/persona_refs/persona_front_neutral.png) in the second input. The crop is specific to this image. If using another square portrait, check the hairline, eyes and chin against the 640 px crop at x 192 and y 16.
3. Keep the general instruction or add the visible clothes, hairstyle, gaze and lighting. For sunglasses, describe the sunglasses. Avoid specifying eye colour when the eyes are hidden.
4. Run once. Look in AlexFinish for the native 1088 × 1360 output and the 1080 × 1350 downsample. Both use the same render. The panel defaults to a fixed seed.

The checkpoints are flux-2-klein-9b.safetensors, qwen_3_8b_fp4mixed.safetensors and flux2-vae.safetensors. The generic version omits scene-specific text. Reproduce the study instruction using `python3 scripts/alexlab/klein_ui.py --schema scripts/alexlab/klein_nodes.json --scene stairs --out /tmp/klein-stairs.json`. Use beach or plaza for the other scenes. These versions expect the original saved scene filenames. Only the small public node schema is checked in.

## Fixed-frame follow-ups

F, G and H read the same 8-bit scene PNG from batch A for each location. Store the files under the server's input directory with names such as `alexlab_scene_beach_27012026.png`. Copy the persona images there from `assets/persona_refs`. For Z, use K's second_crop **identity** output as `alexlab_K_beach_27012026.png` and likewise for the other two locations. The fixed input and the test seed have different purposes. Adjust the paths to match the server.

```sh
lab="$HOME/Pictures/AlexLab-2026-12-14"
comfy_args=(--output "$lab/.." --inputs "$lab/local/input" --require-study-inputs)
python3 scripts/alexlab/finish.py "${comfy_args[@]}" --batch F --suite pose --only repeat short roles light left right --dry-run
python3 scripts/alexlab/finish.py "${comfy_args[@]}" --batch G --suite structure --dry-run
python3 scripts/alexlab/finish.py "${comfy_args[@]}" --batch H --suite pose --seeds 13042024 31102025 --only repeat roles light --dry-run
python3 scripts/alexlab/finish.py "${comfy_args[@]}" --batch Z --suite zfinish --dry-run
```

In Bash, remove --dry-run to submit one batch at a time. Each job is limited to 18 cases. The hash checks target the original private scene and K input files. Omit --require-study-inputs when using your own PNGs under those names. Each trial records the hashes it used. Check the first-pass frame before drawing conclusions about the second pass.

Z adapts [H2logs' workflow](https://github.com/H2logs/Fix-plastic-skin-improve-realism/blob/main/I2I_Z_image_turbo_realism.json). Its outer controls set INT8 ConvRot and the word realism. Our variant uses the pinned BF16 weights z_turbo, z_text and z_vae. It saves the source, an encode/decode control and a same-size sampled image to separate codec changes from sampler effects.

### Try the optional finish in the UI

Open [z-finish.json](z-finish.json) in a separate tab. Choose a saved 4∶5 image in the blue node. The exact test used the native 1088 × 1360 Klein result as a PNG. Leave the seed fixed and try denoise 0.15 and 0.33. Inspect both at the same zoom. The left green node saves the native diffusion result and the right one saves a posting copy. Only the posting copy uses a Lanczos resize and a center crop if necessary. The VAE can trim odd input dimensions. Use a width divisible by 32 and a height divisible by 8 when comparing.

The older ComfyUI AuraFlow node has only the shift control. The newer node adds a sampling option whose default is flow. The UI leaves that optional input unset for compatibility. Rebuild either the general workflow or the pinned beach example with the commands below.

```sh
python3 scripts/alexlab/assets.py --models "$lab/scratch/models" z_turbo z_text z_vae
python3 scripts/alexlab/z_ui.py --schema scripts/alexlab/z_nodes.json --out "$lab/workflows/z-generic.json"
python3 scripts/alexlab/z_ui.py --schema scripts/alexlab/z_nodes.json --out "$lab/workflows/z-beach.json" --scene beach
```

## Inspect without ranking

Open an eligible photograph and choose **Compare with original**. The left side shows the 4∶5 source crop from A and the right side shows the selected stage. Drag the divider or use the arrow keys while the slider has focus. Next and Prev keep the divider at the same percentage. A text-only result has no source comparison. For Z, the input stage is the earlier Klein edit and the slider still compares with the original scene. Include batch A when building the gallery to enable that link.

Use ImageMagick 7, Liberation Sans, OpenCV, NumPy and Pillow. Example after copying results to the local lab directory.

```sh
lab="$HOME/Pictures/AlexLab-2026-12-14"
python3 scripts/alexlab/measure.py "$lab" A B K --out ABK.csv
python3 scripts/alexlab/sheets.py "$lab" A source scene identity grade final --variant control --heading "017 stages" --output stages.jpg
python3 scripts/alexlab/gallery.py "$lab" E F G C B K A D archive
```

Include only batches that exist locally. The gallery checks graph and PNG hashes for current trials. The archive uses a separate CSV inventory. Open index.html locally, select a stage or scene, pin two pictures and compare at full size. Hiding the labels shuffles the cards. The private images, prompts, metrics and web caches stay outside the repository.

### Field notes

The gallery also builds `findings.html` with short visual comparisons. Choose a question, then a group of photos. **Zoom** moves all crops together. **Slider** lets you drag between two frames. Each image links to its full PNG. The page uses local files and omits chapters missing any of their examples. The notes report the original experiments. Running different inputs under the same batch names does not reproduce the evidence.

~~~sh
python3 scripts/alexlab/gallery.py "$lab" A RZ RX SF OT OS LM OH XB L VD SB
~~~

For the protocols, counts and limitations, see [research findings](FINDINGS.md). These reference photos and the resulting PNGs are kept locally.

### First impressions

The same command builds `first-look.html`. Use a folder with completed pairs, for example `VE DV AW TH TN SB A`. The **First look** link in the gallery opens it. Start with a single whole frame, show B and then compare. A first impression is optional. Choose either, a tie or neither. You can flag a defect separately on each frame and add a note. **Reveal settings** shows the method and the common photograph if available. The scene tests can contain the reference subject. They precede the Alex pass.

The queue uses a fixed shuffle. It alternates A and B assignments within each comparison, with the same scene, seed and output stage on both sides. Each question appears once before the second round. The set excludes missing pairs and pairs with identical file hashes. Different file hashes can still encode identical pixels. Author and camera information in the file itself remain accessible, so this is a convenience for personal review. It cannot establish independent human agreement.

The page reads local PNGs. Notes stay in this browser when local storage is available. Export a copy before moving the folder, clearing the browser or closing a private window. The JSON maps the photos and decisions back to runs, records whether settings had been shown, and includes the text you typed. Keep it private. There is no automatic upload.

## Camera tests

Batch L uses text only. P repeats the photographer wording at three seeds. R checks a related wording change with a reference image. U checks guidance in that edit path. Run separate batches for native_styles and quant when checking style adapters and precision. Each command below prints its plan before any GPU work. These examples assume the earlier setup and a local test server with the pinned nodes.

```sh
test_args=(--base-url http://127.0.0.1:18319 --output "$lab/.." --limit 18 --seconds 4800 --cooldown 45 --dry-run)
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch L --suite camera --scenes beach kitchen bus --only plain phone objects cfg negative negative_at_one
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch P --suite observer --scenes beach --seeds 27012026 13042024 31102025
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch R --suite reference_words --width 1024 --scenes beach --seeds 27012026 13042024 31102025
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch U --suite edit_focus --scenes beach stairs plaza --only plain objects cfg negative negative_at_one
```

The diagnostic option --width 1024 projects the reference and the target to the same 1024 × 1280 canvas. The saved production workflow keeps its own 1280 × 1600 dimensions. Compare treatments within one canvas before checking transfer to the larger one.

--cooldown sets a gap between new jobs in seconds. Use it for local testing if needed. No gap is added for previously verified files. The batch limit only controls submissions. The server and any rented machine remain active after the batch. Close an idle rental immediately.

Use --reserve only for six independently saved *synthetic* Alex portraits disjoint from the input and training files. The check rejects identical file hashes. Near-duplicates or a shared generating process remain possible. The canonical portraits also appear in the training set. They are unsuitable as an independent test of the trained LoRA. The local face proxy uses the largest eligible central face, skips scene inputs, and stores no vectors. It can fail on sunglasses, strong rotation, small faces and crowds. Check the detected box. Colour, fine detail and face scores do not establish photographic realism. Inspect full frames at phone size and defects at native resolution. Record disagreements and cases without a preference.

### A second shot, with the original clothes

The `adjacent` suite uses a fixed description of the same view at approximately the same instant, no requested recolour, General Edit v2, Euler and Simple, CFG 1, eight steps. The first stage has no Alex references. Inspect the result beside A's **source** output. D and R used different instructions, so their outputs do not isolate wording.

~~~sh
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch J --suite adjacent --scenes beach --width 1024
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch V --suite repeat_controls --scenes beach --width 1024
~~~

- `aligned`, `beside` and `quarter` change the token grid. `one`, `half`, `tenth` and `tiny` keep the grid aligned while changing the reference attention factor. These are factors, not probabilities.
- `soft256`, `soft128` and `soft64` remove fine detail from the VAE reference before it is resampled to the target grid. The separate visual-language encoder sees the original at its usual setting. Check for blur and copied silhouettes.
- `same4` splits the unchanged schedule after step four. Compare against `aligned` to quantify numerical change from splitting. `text2`, `text4` and `text6` switch from the edit branch to text alone after the indicated number of steps. `weak4` keeps visual conditioning with reduced reference weight. `beside4` and `beside_first4` change placement in opposite directions. The second segment continues with the remaining noise and adds none.
- `no_clause` leaves out the second-shot sentence. V is a separate ablation against the red dress R control.

### Follow a second take all the way through identity

The J2 and J3 tests hold the schedule at eight Euler steps. They switch from the aligned edit model with grounded conditioning to the plain generator with text conditioning at different points in that schedule. The last segment continues the same partially denoised latent. It adds no new noise. The J2 control labelled aligned uses the edit model for the entire schedule. The start of J2 requires the three named, cropped scene inputs above.

```sh
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch J2 --suite timing --scenes beach stairs plaza --width 1024
python3 scripts/alexlab/experiment.py "${test_args[@]}" --batch J3 --suite timing --scenes beach stairs plaza --width 1024 --only text3 text4 text5 --seeds 13042024 31102025
```

Once J2 exists, the following commands use the **newly generated scene** as the input to the editor. They verify the recorded hash before copying a PNG to the input folder. The first takes are 1024 × 1280 in this study. The 1080 × 1350 output is a small enlargement. For the native 1088 × 1360 test, use that first-pass width for a separate experiment. Follow the optional node setup below before rendering identity trials.

```sh
python3 scripts/alexlab/adjacent_finish.py --lab "$lab" --root "$lab/local" --batch JA --prompt short tones --texture off z33 --dry-run
python3 scripts/alexlab/adjacent_finish.py --lab "$lab" --root "$lab/local" --batch J5 --scenes beach plaza --cutoffs 5 --prompt short tones --texture off z33 --dry-run
python3 scripts/alexlab/describe.py --lab "$lab" --root "$lab/local" --batch d1 --requests brief direct finish --dry-run
python3 scripts/alexlab/describe.py --lab "$lab" --root "$lab/local" --batch d2 --cropped --requests brief direct observe contents --dry-run
```

Remove `--dry-run` to queue. JA pairs the same Krea frame and Klein seed with short wardrobe directions or a check on the specific colours and shadows visible in that frame. Each resulting identity edit gets both a direct composite and an optional texture pass. The saved mask identifies the region that could change. The caption trial writes only text, graph and metadata under `meta/captions`. It audits the existing Krea encoder's description of the source and the visible accessories in each new take. Its generated text is independent from the manually matched JA trials.

Use the analysis environment with OpenCV for the palette and mask checks once the associated batches have finished.

```sh
python scripts/alexlab/take_colour.py "$lab" A J2 --out "$lab/J2-color.csv"
python scripts/alexlab/check_lock.py "$lab" JA --inputs "$lab/local/input" --out "$lab/JA-verified.csv"
```

### Five-step comparisons

The J5 experiment applies the Alex editor to J2's beach and plaza pictures after five guided steps. JD changes only the caption source at that cutoff. Its `result.json` stores the prompt actually sent to both paths as `text["730"][0]`. The unmodified small encoder provides four candidate captions. Manual and minimal controls keep the same text across both paths. IX compares the V1 and V2 [dx8152 adapter](https://huggingface.co/dx8152/Flux2-Klein-9B-Consistency) on fixed first renders from A. The author’s [two-image graph](https://huggingface.co/dx8152/Flux2-Klein-9B-Consistency/blob/main/Double%20Image.json) references a training-era adapter filename. The filenames in the manifest are from the released files.

~~~sh
ui="$lab/local"
url="http://127.0.0.1:18319"
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch JD --suite caption_test --scenes beach stairs plaza --width 1024 --base-url "$url" --cooldown 30 --seconds 4800 --dry-run
python3 scripts/alexlab/assets.py --models "$lab/scratch/models" dx1 dx2
python3 scripts/alexlab/finish.py --output "$lab/.." --inputs "$ui/input" --batch IX --suite versions --base-url "$url" --cooldown 32 --seconds 3600 --require-study-inputs --dry-run
~~~

### Isolate specific phrases from a generated caption

The JD automatic captions changed several details at once. JF pins three actual caption strings from that batch, including punctuation. To verify the first seed, compare the JF replay against the JD direct captions at the beach and plaza, and the brief caption for the stairwell. Only the exact fragment about focus or the sentence about other visitors changes in each paired test. The additional seed uses the same saved wording.

~~~sh
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch JF --base-url "$url" --cooldown 30 --seconds 4800 --suite scene_clauses --scenes beach stairs plaza --seeds 27012026 13042024 --width 1024 --dry-run
~~~

### Is extra scene detail changing focus or composition?

[MISA's ImageFX comparisons](https://note.com/ai_banana/n/n832e87dd7e84) and a [Z-Image discussion](https://www.reddit.com/r/StableDiffusion/comments/1qcnfbj/z_image_turbo_any_way_to_fix_blurry_bokeh/) supplied two testable ideas. Give the surroundings more words, or put the location before the person. The [order study](https://arxiv.org/abs/2603.03714) suggests a spatial side effect. For each scene make four renders, crossing mention order with extra setting detail. Keep the two blocks intact within each order pair. Hold the crop, seed, first five guided steps, last three text steps and the fixed request constant. The extra sentences have concrete content specific to the place. They can change layout in addition to conditioning length.

~~~sh
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$lab/.." --limit 18 --seconds 4800 --suite setting_order --batch JO --scenes beach stairs plaza --seeds 27012026 --width 1088 --cooldown 35 --dry-run
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$lab/.." --limit 18 --seconds 4800 --suite setting_order --batch JP --scenes beach plaza --seeds 13042024 31102025 --width 1088 --cooldown 35 --dry-run
~~~

Remove the dry-run flag to collect the cases. Inspect changes to people in the distance, the scale of the main face, clothing and overall layout. The stairs are an interior control with few distinct objects on one side. For the phone directory use the separate download instructions under the camera check.

~~~sh
python scripts/alexlab/edge_width.py "$lab" A J2 J3 JA JD JV TB --phones "$phones" --out "$lab/edges-take.csv"
python scripts/alexlab/edge_width.py "$lab" JO JP --stages scene --out "$lab/edges-order.csv"
~~~

Use the median 15–85% width of sufficiently isolated transitions on the two outer strips of a 960 × 1200 area-reduced image. The CSV separates the left and right sides, contrast ranges, and near-horizontal and near-vertical normals. The 12-pixel sampling window omits very broad transitions. Less than 40 edge samples or four occupied 32-pixel squares gives a blank value. Counts refer to pixels, so adjacent samples on the same line are dependent. Treat an image as one observation. Compare similar content, count changes in subject size separately, and inspect contact sheets at the same scale. See [Marziliano and colleagues](https://malea.winkler.site/Publications/icip2002.pdf) for edge spread and [Narvekar and Karam](https://pubmed.ncbi.nlm.nih.gov/21447451/) for contrast dependence. Our screen implements neither paper's full perceptual metric.

### Duplicate subjects

The last plaza seed in J3 produced a second foreground woman under three different cutoffs. The JN controls repeat the exact five-step path, modify the text alone, then change which references influence the last three steps. They use the failing seed and one seed that previously gave a single subject.

~~~sh
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch JN --suite doubling --scenes plaza --width 1024 --base-url "$url" --cooldown 30 --seconds 4800 --seeds 31102025 13042024 --dry-run
~~~

The `large_faces` column is a prompt for inspection. It counts large central detections over 62% of the largest eligible face area for scene, identity and final stages. The count uses bounding boxes alone. A real couple could also trigger it. A missed face or two very different scales can evade it. The offline viewer hides the notice in blind mode.

#### Independent wording check

The original two seeds were selected after viewing the J3 output, so the discovery set cannot test how often this occurs. JV holds the plaza, 1024 × 1280 and the split after step 5 constant. The following nine seeds were fixed before making images. They are the high 32 bits of SHA-256 on UTF-8 `plaza-compare-0` to `plaza-compare-8`. Review the pairs in order and retain all failures. The primary check is two similarly dressed foreground women in one frame. Confirm at full resolution even if the automated warning is absent. Separately flag hands, pose and background copying. A lower duplicate count is of little use if it forces a near-copy.

```sh
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch JV --base-url "$url" --cooldown 30 --seconds 4800 --suite doubling --scenes plaza --width 1024 --only second moment --seeds 3209955648 3099079138 1205347777 3610019098 3064144954 1322644719 2269085594 3476224866 4041663555 --dry-run
```

### Use distances instead of the original photograph

DP tests a suggestion from [a Krea user](https://www.reddit.com/r/comfyui/comments/1v4a0w9/krea_2_depth_lora_first_impressions_how_to_get/) who describes simple poses following a depth map more reliably than hands in action. [An independent ComfyUI example](https://note.com/kongo_jun/n/nb6f047a529c9) reports a style change. Expect position and framing to follow the reference more closely than when using text alone. Inspect lost sunglasses, the hand on the railing, pose, apparel, camera pitch, bystanders and colour separately.

Use the [facok ComfyUI node](https://github.com/facok/comfyui-krea2-controlnet/tree/79ebfd3bd80d2180b334dd7ce57f3c9ddaa0848f) at the linked revision. The isolated local run uses only its two Python files and a stock Krea Turbo FP8 path. The [adapter author](https://huggingface.co/Patil/Krea-2-depth-controlnet) uses Depth Anything V2 Large. This test substitutes [Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) on CPU, a bilinear upsample, a per-frame normalisation and an 8-bit PNG. The inputs come from the cropped A sources. Check the near objects are bright before running the trial.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" depth_krea dav2 dav2_cfg dav2_pp
CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 python scripts/alexlab/prepare_depth.py --models "$models" --root "$lab/local" --lab "$lab"
python3 scripts/alexlab/depth_trial.py --lab "$lab" --root "$lab/local" --batch DP --base-url "$url" --dry-run
~~~

Remove the dry-run flag to render. Use one fixed seed across all six variants per scene, eight Euler steps, simple, CFG 1, 1024 × 1280. First compare words alone with three adapter strengths at .6, 1 and 1.15. Then keep strength 1 and add a sentence about hand or foot placement, then a sentence about light and colour. The node varies the block weights. The expanded control projection stays attached across all nonzero strengths. This measures a control package. It does not isolate a linear percentage of resemblance. There is no RGB reference, Alex, style adapter or other edit in the sampler.

### Compare pose before and after a camera shift

The CPU analysis uses MediaPipe 0.10.32 in a separate environment with OpenCV and NumPy. Download both [pose landmarker bundles](https://github.com/google-ai-edge/mediapipe-samples/blob/main/examples/pose_landmarker/ios/RunScripts/download_models.sh) with the version fixed below. The script checks their SHA-256 digests before loading. Keep the cropped A sources local.

~~~sh
mkdir -p "$lab/scratch/masks"
for kind in full heavy
do
    name="pose_landmarker_$kind"
    curl --fail --location --retry 2 "https://storage.googleapis.com/mediapipe-models/pose_landmarker/$name/float16/1/$name.task" --output "$lab/scratch/masks/$name.task"
done
python scripts/alexlab/pose_check.py "$lab" A J2 J3 JD TB DP --out "$lab/pose.csv"
~~~

Each row compares a generated scene to the A crop before any identity edit. The estimator needs five shared points from the nose, shoulders, elbows, wrists, hips, knees and ankles, each with presence and visibility at least .55. Width is the unit for both axes. The median distance captures framing as well as pose. The centred distance removes scale and translation only. A left or right label uses the subject's own side. Check missing wrists, large individual residuals and detector failures. These two related estimators can both miss the same mistake.

### Can the vision encoder carry a new scene on its own?

VE adapts [this shared Krea graph](https://github.com/mholtgraewe/comfyui-workflows/blob/main/krea-2-ref2img.json). Use the same native Turbo FP8, Euler, simple, CFG 1, eight steps across this study. Compare an empty prompt with the scene picture in the visual language model at a long side of 1145 versus 512, then compare the larger one with a short instruction. A second group uses the normal 768 projection and a scene description. Compare image tokens for all eight steps with the first five. In the last control restore General Edit and its aligned source patch for the same first five. The reference graph uses a different model package, latent initialization, sampler and schedule. These six cases isolate the image-conditioning idea.

~~~sh
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch VE --suite vision_only --scenes beach stairs plaza --seeds 27012026 --width 1088 --limit 18 --seconds 4800 --cooldown 35 --dry-run
~~~

DV pairs the first and third VE inputs with the depth control. The original source crop stays at native resolution in this experiment. On our three original uploads the long side after cropping was 1130, 1125 and 1190 px (beach, stairs and plaza). The cap reduces only the last to 1145. The depth map comes from the same crop independently resized and saved by A. Keep the original three reference files in place. The command records their checksums along with those of the depth path.

~~~sh
python3 scripts/alexlab/depth_trial.py --lab "$lab" --root "$lab/local" --batch DV --base-url "$url" --suite vision --width 1088 --dry-run
~~~

The empty-prompt arm varies strength through .75, 1 and 1.15. The short-instruction arm uses .85, 1 and 1 plus a hand/foot instruction. Compare each to VE at the same seed and size before drawing conclusions about depth. A useful result would keep the pose and reference light, avoid the original screenshot buttons and change the people behind the subject. Check whether anyone is duplicated and whether the hands touch the correct surfaces.

VR tests more of the [shared empty prompt setup](https://github.com/mholtgraewe/comfyui-workflows/blob/main/krea-2-ref2img.json) at 1088 × 1360. Start with the VE blank result. Then vary only the decoder, then the schedule. Compare Turbo FP8 against RAW FP8 with rank-64 and rank-256 Turbo weights. For rank 256 compare two initial latents at the top of the schedule. A final check removes the first step before injecting noise into the encoded photograph. That changes step count as well as starting noise.

The [native scheduler](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/samplers.py#L696) accepts alpha .5 and beta .7. These match the [beta57 schedule](https://github.com/ClownsharkBatwing/RES4LYF/blob/56e44755d866c87ff9cb4b6608c8e42155db6ecc/sigmas.py#L1420). The public graph uses a different sampler, exponential DDIM with eta .5, RAW INT8 and a larger canvas. Comfy's built-in ddim path calls Euler for this case. It cannot stand in for all of the other sampler's controls. Our Euler result isolates the initial latent within the test graph.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" raw distill distill256 wan_vae
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch VR --suite vision_schedule --scenes beach stairs plaza --seeds 27012026 --width 1088 --limit 18 --seconds 4800 --cooldown 35 --only wan beta rank64 rank256 stored lower --dry-run
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch VL --suite vision_schedule --scenes beach stairs plaza --seeds 27012026 --width 1088 --limit 3 --seconds 1200 --cooldown 35 --only lower_empty --dry-run
~~~

VL is the companion check at the lower starting sigma with an empty latent. It keeps both the seven remaining steps and the image conditioning in the language model. Compare it with VR lower to isolate the encoded starting image.

### How long should the depth constraint last?

DT follows a [second thread on Patil's depth model](https://www.reddit.com/r/StableDiffusion/comments/1v4a1t8/krea_2_depth_lora_first_impressions_how_to_get/). The original post repeats another report, while the comments disagree on Turbo and suggest starting with two or three RAW steps. These are adaptations. The exact schedule and CFG were unspecified.

Keep the DV short instruction, crop, image tokens, depth weight 1 and seed. First check that two plus six Euler steps with full control recover the unsplit eight-step image. Then stop the depth control after step two or five. Separately, use one ten-step schedule at CFG 1, RAW FP8 for two or three steps, then the same RAW model with a rank-256 Turbo adapter. Compare two steps against the same split without depth. All continuations use the leftover latent with no new noise. The RAW series tests a hybrid. RAW alone requires separate tuning.

~~~sh
python3 scripts/alexlab/depth_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch DT --suite timed --width 1088 --dry-run
~~~

### How much visual guidance competes with a change request?

DR and DC keep the 1088 × 1360 output canvas, depth map, seed, eight simple Euler steps and weight 1. Only the vision encoder sees a smaller picture. The last case removes the picture from that encoder. The depth map stays active. ComfyUI's grounding limit of zero would send the original full-size picture. Use a text-only encoder instead for this last case.

DR gives the exact short request from DQ alone. DC describes the entire desired scene with the garment or eyewear change already in place. Compare the correct garment colour at the waist, skirt and sleeves separately. At the plaza, check bare eyes and head angle. [The examples from Krea](https://github.com/krea-ai/krea-2/blob/main/docs/prompting.md) and [this discussion of two passes](https://www.reddit.com/r/StableDiffusion/comments/1w16ymw/workflow_suggestions_for_editing_on_krea_2/) motivate testing a description before resorting to another edit.

DG keeps the DC caption. With a photo and text in the positive path, and the same text without the photo in the second path, [ComfyUI's default prediction blend](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/samplers.py#L592) at 0.25, 0.5 or 0.75 interpolates two predictions. Both see depth. At the endpoints run the respective direct paths. The final variant removes image tokens after two steps, retaining the control adapter. The idea is related to [Fill's reference guider](https://github.com/filliptm/ComfyUI_Fill-Nodes/blob/main/docs/krea-reference-control-scope.md). DG has one whole-photo reference and no role instructions, masking, or context mode. Midpoint runs can cost more as they evaluate both conditions.

~~~sh
for pair in DR:resolution DC:caption DG:blend; do
  python3 scripts/alexlab/depth_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch "${pair%:*}" --suite "${pair#*:}" --width 1088 --cooldown 35 --dry-run
done
~~~

For the [clothing audit](garment.py) use the local research environment only. The [segmentation model](https://huggingface.co/mattmdjaga/segformer_b2_clothes) lists its licence as other. Its weights stay out of the workflow. The analysis combines dress, upper body clothing, skirt and trousers because the labels can disagree on a single garment. It selects a substantial central region, then samples the upper and lower portions separately. A dominant colour here requires its 8-bit channel to lead each other channel by at least 22 levels. A value below 32 in every channel counts as dark. These are checks on colour coverage, subject to segmentation and exposure errors. Verify sleeves, shadows and garment shape visually.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" garment garment_pp garment_cfg
CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1 python scripts/alexlab/garment.py "$lab" DI DQ --models "$models" --out "$lab/garment-Dstart.csv"
~~~

The [alternate check](clothing_points.py) runs in the MediaPipe environment used for the pose test. It samples four small squares along the shoulder-to-hip centreline at 39%, 72%, 101% and 117% of that length. For each square it reports the median per-pixel difference between the target channel and the larger of the two others, using both the Full and Heavy landmarks. Inspect these positions if the hand overlaps the dress, the body is sideways, or the two estimators disagree. This check covers the body of the dress. Inspect sleeves and belts separately.

~~~sh
python scripts/alexlab/clothing_points.py "$lab" DR DC --out "$lab/dress-points-caps.csv"
~~~

### When does stronger guidance help a short edit?

An [exchange about Krea Turbo](https://www.reddit.com/r/StableDiffusion/comments/1vbkb2b/looking_for_the_workflow_that_changes_cfg/) recalled applying more guidance for the first part of a run. The speakers disagreed on whether it works in a short schedule. The linked example was missing. GC uses the native [CFG Override](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy_extras/nodes_custom_sampler.py) from the installed ComfyUI revision. It keeps a single sampler invocation.

~~~sh
python3 scripts/alexlab/depth_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --suite guidance --batch GC --width 1088 --cooldown 35 --dry-run
~~~

The short requests, depth, full photo, steps and seed match DR. Compare **one** to DR/source, then **flat** (1.6 throughout), **early** (1.6 on steps 1–4), **late** (1.6 on 5–8) and **strong** (2 on 1–4). Otherwise guidance is 1. **text** uses early guidance and includes the same photograph in the empty branch. This changes what the two predictions disagree on. The threshold .438 lies between 3/8 and 4/8 of the simple Flux schedule, with both sides of the comparison using the model's sigma transformation. This split is specific to eight simple steps at full denoise.

### Repeating the same request without cache hits

The [FP8 LoRA report](https://github.com/Comfy-Org/ComfyUI/issues/15365) and an [earlier Krea report](https://github.com/Comfy-Org/ComfyUI/issues/14692) give two accounts of fixed seeds producing different results. Neither establishes the cause here. Compare only on the private guarded server. Place [lab_fingerprint.py](lab_fingerprint.py) in its own custom node directory as `alexlab_fingerprint/__init__.py`, include this directory in the node allowlist, and pass `--cache-none` when starting the server. Keep the memory and cooling limits. The script checks the command line and refuses cached runs.

RH compares a saved depth map, on-the-fly depth calculation, the browser graph clipped at the first decoder, and an exact repeat of the saved map path. Each job records hashes for seven tensors. The first three hold the RGB crop, the depth image, and the control image resized for encoding. Control latent, prompt and vision embedding, sampled latent, and floating-point decoder output follow. Verify the panel prompt and the scene again after PNG storage. A matching saved PNG does not ensure the floating-point decoder outputs match. Use the same live server and three original exported graphs as DI.

~~~sh
python3 scripts/alexlab/replay_trial.py --lab "$lab" --root "$lab/local" --batch RH --base-url "$url" --dry-run
~~~

RK tests the order of the DR jobs. Start on a fresh isolated server with ordinary caching. It checks all 18 original graphs, photos, depth maps and saved results before starting. The five photo settings also record the same tensor hashes as RH. The text-only job must keep the original unused photo branch pruned. The report compares the largest photo setting to the uncached RH disk inputs. The alternate sequence renders only the original size followed by text only. The photos sequence renders just the original size. Use a fresh batch name and server for each. Add `--cold` if comparing one of these orders on a fresh `--cache-none` server.

~~~sh
python3 scripts/alexlab/order_trial.py --lab "$lab" --root "$lab/local" --batch RK --base-url "$url" --dry-run
~~~

### Check the matched seeds

The [paired measurements](scene_pairs.py) join VE, VW, DV and DW by scene, seed and treatment. Keep rows for missing detections and save the two pose estimators separately. A difference is the second value minus the first, and needs both readings. Eyewear requires agreement between two parsers. The table reports the number of matches with the expected state over the number scorable. Zero is a valid wrist error and a missing wrist has no error measurement. Compare blank to blank100 and short to brief100 for the direct depth contrasts. The aligned edit and the added hand instructions are different conditions.

~~~sh
python3 scripts/alexlab/scene_pairs.py "$lab" --blocks "$lab/blocks-seeds-8.csv" --out "$lab/paired-seeds"
~~~

### Does adding a reference latent affect the native model?

LT checks the claim in [the Earngenix tutorial](https://www.earngenix.com/tutorials/krea-2-character-consistency-comfyui) using one neutral synthetic Alex portrait and a written scene. A [community discussion](https://www.reddit.com/r/StableDiffusion/comments/1ulnjxs/character_consistency_on_krea2_1st_approach_no/) also questions the role of this input. The [native Krea model](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/ldm/krea2/model.py) checks for an active reference method. The vision side still operates in its absence.

All tests use TextEncodeQwenImageEditPlus with an image and no VAE input, an empty 1088 × 1360 target, the local FP8 Turbo and FP8 text encoder, Wan 2.1 VAE, Euler and simple. These are adaptations of the author's square BF16 example. Compare vision and plus at eight steps and CFG 1, then guide and guide_plus at twelve steps and CFG 2.5. In each pair only the second adds a VAE-encoded ReferenceLatent. Two additional eight-step positive controls explicitly choose index or index_timestep_zero via FluxKontextMultiReferenceLatentMethod. These controls test sensitivity. The native checkpoint was not tuned here to use these extra tokens.

~~~sh
python3 scripts/alexlab/latent_trial.py --lab "$lab" --root "$lab/local" --batch LT --base-url "$url" --dry-run
python3 scripts/alexlab/latent_trial.py --lab "$lab" --root "$lab/local" --batch LD --delay --base-url "$url" --dry-run
python3 scripts/alexlab/latent_trial.py --lab "$lab" --root "$lab/local" --batch LN --crop --base-url "$url" --dry-run
~~~

LN follows a [clothing leak reported by another user](https://note.com/abechin_t/n/n2a250fde1022) and the white shoulder visible in LD. It repeats five LD tests with only the portrait changed to a 640 × 640 head-and-hair crop, 192 pixels from the left and 16 from the top. The native Qwen edit encoder scales both square views to 384 × 384. This also enlarges the head and removes the ends of the hair. The whole2 control repeats LD text2 with the entire portrait. Record a visible extra garment separately from duplicate subjects. White fabric alone is ambiguous in the plaza scene where a sleeveless white top was requested.

LD tests [a composition idea from rakshazi](https://github.com/rakshazi/krea2-prompting/blob/main/references/reference-images.md) on an adult portrait and one written scene. The author describes two references. This adaptation gives the scene alone one, two or four of the first eight steps and introduces the same face portrait on the next step. It uses two contiguous Euler segments instead of percentages, so both instructions cannot fire on the same boundary. The original seed and noise carry through. Headline comparisons use the same second instruction. `named2` changes the second instruction to identify the subject once by picture number, `same2` keeps the image throughout to check the split itself, and `no_photo` uses words throughout.

Review the one-pass trials at full frame before measuring identity. A copied portrait in a corner can score highly even with another main subject in the scene. The [manual screen](portrait_order.py) needs one local CSV per batch with columns `case,appearance`. Enter one row per case with a mark of `single`, `duplicate`, `overlay`, `grid`, `absent`, `uncertain` or `control`. A single leading figure can have incidental background visitors. Use `control` for the text-only LD and scene-only VX/VY frames. Only a marked single with one large detected face is compared to the six other synthetic Alex pictures. Suppress scores for all others.

~~~sh
python3 scripts/alexlab/portrait_order.py "$lab" LT "$lab/labels-LT.csv" --reserve "$reserve" --out "$lab/portrait-LT.csv"
~~~

### Can the existing Alex adapter work in isolation?

The [saved Krea adapter](../../training/KREA2_SELECTED_CHECKPOINT.md) was trained on Raw with rank and alpha 32. [Diffusers](https://github.com/huggingface/diffusers/blob/main/examples/dreambooth/README_krea2.md) and [Musubi](https://github.com/kohya-ss/musubi-tuner/blob/main/docs/krea2.md) both describe training on Raw and validating on Turbo. That pairing alone cannot explain a soft result. A [creator's study](https://gist.github.com/alisson-anjos/de6da1e6d318e0567d978aed11e7b3ad) suggests comparing subsets of an already trained LoRA. It also reports losing expressions with an attention-only variant on Qwen. These are exploratory tests on a different architecture.

Use the isolated server with `--cache-none` and an additional **temporary** LoRA search path. Include the repository LoRA directory in the same server's search paths. Download the original Alex file via Git LFS. The script checks its SHA-256, module layout, tensor pairs and offsets. The first command makes four compact subsets in the temporary path. A second preparation verifies the same files without replacing them. Each subset contains unchanged pairs of matrices from the original, with new offsets and minimal metadata. There is no training or change to the original file.

```sh
parts=(--lab "$lab" --loras "$lab/scratch/models/loras" --batch LP --suite parts --base-url "$url")
python3 scripts/alexlab/adapter_parts.py "${parts[@]}" --prepare
python3 scripts/alexlab/adapter_parts.py "${parts[@]}" --dry-run
```

| Batch | Suite | Compare on a kitchen laugh, a turn in a shop and a full-length stair shot |
|---|---|---|
| LP | parts | Off, all 256 pairs, drop text fusion (224), drop gate and up matrices in each MLP (192), all attention (160) and main stack attention only (140). |
| LQ | words | Off, full and all attention with and without the same appearance clause, following [Veluna's fixed description example](https://note.com/veluna/n/nbb73d0e2374b). |
| LSS | weight | Off, full at .35, .65 and 1, all attention at .65 and 1. |
| LUG | groups | Off, full, text fusion only, main MLP only, main attention only and all main layers. Prepare first to make the two extra subsets. |

These are separate sets of 18. Remove `--dry-run` to queue a set. Use one fixed prompt per scene in LP, including the training phrase and trigger even with the adapter off. The comparison uses 1088 × 1360 Turbo FP8, Euler, simple, eight steps, CFG 1, the Wan 2.1 decoder, seed 27012026 and weight .65 unless varied. No image, scene conditioning, other adapter or post-processing enters these scenes. Elements of the main Krea stack can process both text and image tokens. The label “main” distinguishes those 28 blocks from the four text fusion blocks.

Inspect mouth shape, head direction, clothing, environment, face scale and local detail before consulting held-out cosine similarities. A single pose per scene cannot measure consistency across random seeds. See `portrait_order.py` for the whole-frame checks. The unconditioned outputs here are synthetic, use the same character trigger and provide a comparison for unintended resemblance.

### Separate tonal range, visible skin detail and eye contrast

The [FaceContrast paper](https://arxiv.org/html/2610.26517v1) measures three properties independently. The [author repository](https://github.com/nuniniyujin/FaceContrast) announced later code release at the time of this test. The local calculation follows the paper's equations, using YuNet and two [yakhyo parsers](https://github.com/yakhyo/face-parsing) in place of its detection and masking pipeline. Use it on the training set or generated shots. It does not recognise people or rate the likelihood that an image is real.

```sh
python3 scripts/alexlab/face_contrast.py "$lab" training --out "$lab/contrast-training.csv"
python3 scripts/alexlab/face_contrast.py "$lab" LP --out "$lab/contrast-LP.csv"
```

Install the diagnostic weights as for the eyewear study. This script checks the hashes of all 30 original image and caption pairs for the training report. The generated-image check uses completed manifests. Select saved stages with `--stages scene identity final` as appropriate. The script refuses an existing output filename. The standard view measures local lightness variation at five scales and skin texture after resizing to 585 × 820. The native view measures texture on the inner skin area at the original pixel scale. A different face size can change the measurements in opposite directions. The original size and its fraction of the frame travel with every row. Do not compare scenes or scales as if the subjects were framed the same.

The eye result is omitted for frames with eyewear detected by either parser, a small crop or insufficient visible eye area. The two masks are estimates. Check for tiny faces, glasses, head angle, shadows and duplicated people by eye. A high texture value may also come from noise, sharpening, hair or a shadow crossing the cheek.

### Isolated reference attention

RI follows [the Krea 2 ReID graph](https://huggingface.co/yijunwang2/krea2-reid/blob/da2d32b1aaaa62fdba496e3d1bec856cc94238c3/workflow/krea2_reid_comfyui.json) with [Ostris's corresponding nodes](https://github.com/ostris/ComfyUI-Krea2-Ostris-Edit). This is an independent adapter with its own training setup. The node package used for the test has Git blobs `b5c680b7104580c7bee30ab01d6dab21ec7dd242` for nodes.py and `39a8c6bf593f484470ded4f9172655157d6845db` for __init__.py. The script accepts the original downloaded workflow for comparison without executing the downloaded file.

~~~sh
python3 scripts/alexlab/assets.py --models "$lab/scratch/models" int8 reid krea_text_bf16 krea_vae
python3 scripts/alexlab/reid_trial.py --lab "$lab" --root "$lab/local" --batch RI --base-url "$url" --workflow "$lab/workflows/official-reid.json" --dry-run
~~~

The graph check permits a different text, seed, portrait filename, a 4∶5 height at width 1024 and saving the decoded output in place of its preview. The actual tests use width 1088. Both branches use the same prepared image, indexed reference at time zero and enabled K/V cache. The reference loader receives one image. The clothing, light and scene details are in the same written descriptions as LD. The author example uses a square gallery portrait. Treat this as a test of their method in our scenes.

* **head** starts with a 640-pixel square centred on Alex's head and hair, then scales to 384. **whole** and **compact** change the input crop to 1024 or 512 pixels. All crops are from the same neutral portrait.
* **weak** lowers adapter weight from 1 to 0.7. **fp8** changes the INT8 ConvRot Turbo backbone to FP8 scaled. **solo** explicitly directs the model to the woman in Picture 1. They each keep the head crop.

Check for an extra subject, the portrait's shirt appearing under the dress, the requested pose, eyewear and arm movement. These are all single portrait and text tests. They cannot establish that the same identity survives a photograph of the target location.

### Let the scene form before introducing the portrait

[Bridge](bridge_trial.py) continues the same eight-step sample when switching to ReID. It uses FP8 scaled Turbo, BF16 Qwen and the Qwen Image VAE throughout. No decoded image is fed through a second render. This combination is a local experiment. The [ReID author](https://huggingface.co/yijunwang2/krea2-reid) supplied the one-image adapter.

~~~sh
python3 scripts/alexlab/bridge_trial.py --lab "$lab" --root "$lab/local" --batch RX --base-url "$url" --suite written --dry-run
python3 scripts/alexlab/bridge_trial.py --lab "$lab" --root "$lab/local" --batch RY --base-url "$url" --suite auto --dry-run
python3 scripts/alexlab/bridge_trial.py --lab "$lab" --root "$lab/local" --batch RZ --base-url "$url" --suite pairs --dry-run
~~~

* **RX** keeps the written description for the last six steps. **all** repeats the RI FP8 recipe split into two samplers. **words**, **map**, **photo_first** and **both** cross depth on/off with visual input on/off in the first two steps. The visual input here is the scene image as seen by Qwen. **brief** changes the opening instruction when both are on. All six finish with the same portrait, with no scene image in the last six steps.
* **RY** requires no written scene from the user. It begins with the short scene instruction, a scene photo and depth. **repeat** keeps those settings throughout and is a control with no Alex. **plain** switches to Alex and a short generic instruction after two steps. **both1**, **both2**, **both4** and **both6** switch at the specified step and let Qwen see the scene and Alex together. The ReID patch receives only the Alex reference latent. The new two-picture wording and the second image change together when going from plain to both2.

* **RZ** repeats the automatic two- and four-step settings and inserts three between them. The combination of two new seeds (13042024 and 31102025), three scenes and three handoff times gives 18 images. Only the two sampler boundaries vary within each matched trio.

Check which scene features survive, who is the main subject, and whether a late change still changes the face. Mark the RY repeat row for each scene as `control` in the appearance screen. Inspect crops as well as thumbnails.

### Two photos in a single visual prompt

VX and VY adapt the [shared character and pose workflow](https://github.com/KonokoAz/ComfyUI-Krea2-Reference/blob/master/workflows/krea2_reference_character_pose.json). The example borrows the character's clothes. We want Alex's face and hair, with the clothes from the scene. We also want a vertical frame. Hold the BF16 Qwen3-VL text encoder, FP8 Turbo, Qwen image VAE, empty canvas, eight Euler steps, simple schedule and CFG 1 fixed. VX uses no depth. VY uses full depth for eight steps. Neither uses a second identity edit. This gives another way to check if the identity stage adds an overall colour cast.

Use the reviewed [KonokoAz encoder](https://github.com/KonokoAz/ComfyUI-Krea2-Reference/blob/master/__init__.py) on the experiment server. The tested source file has Git blob `68a00fdda8d586ec544a7b11419f0672e9927904` and SHA256 `b3357f29a3c7e565c7db40ae750224c9dee0c73447187d749326300dbbb07c63`. These jobs need only the encoder, without the optional reference LoRA, background removal, patch shuffling, or layout split.

* **photo** uses just the scene at 256 pixels on the long side. This control also omits the identity sentence.
* **whole** adds the entire Alex portrait at 1024. **close** substitutes the 640-pixel square face and hair crop, also presented at 1024.
* **equal** uses the crop and scene at 512 each. **finer** uses 1024 each. **reverse** changes only the order and picture numbers from close.

~~~sh
python3 scripts/alexlab/dual_view.py --lab "$lab" --root "$lab/local" --batch VX --base-url "$url" --dry-run
python3 scripts/alexlab/dual_view.py --lab "$lab" --root "$lab/local" --batch VY --depth --base-url "$url" --dry-run
~~~

### Does the reference recipe work on three new photos?

The [independent scenes](reference_holdout.py) use three other photographs from earlier project workflows. Use local files that you are allowed to edit. The private images do not go into the repository. Place a sunset beach, a seat beside red leaves and a seated indoor shot in the ComfyUI input folder under the names `alexlab_check_sunset.png`, `alexlab_check_leaves.png` and `alexlab_check_sofa.png`. Use a 4∶5 crop. For the unusually tall sofa reference, the rectangle occupies the top 83.2% before the centre crop. The source checksums go into each local record. Use the New Take installation on ComfyUI 0.43.

~~~sh
python3 scripts/alexlab/reference_holdout.py --lab "$lab" --root "$lab/local" --batch WJ --base-url "$url" --dry-run
python3 scripts/alexlab/reference_holdout.py --lab "$lab" --root "$lab/local" --batch WK --base-url "$url" --modes written --visitors --dry-run
~~~

Compare four or five aligned steps out of eight, with either a handwritten description or no request and both automatic descriptions. WK adds a sentence asking other visitors to move to the handwritten trials. Check whether it creates extra people in an empty scene. The graph saves the exact source crop, new Krea frame, raw Klein and Z passes, local edit without Z, composite with Z and posting copy. Both composites use the generated scene as their base. There is no depth map or shadow adjustment. Fixing three switch links in these API runs avoids repeated model passes during lazy evaluation with caching disabled. The original switch-based WH pilot used the extra sentence and a single sunset trial.

For the [empty beach check](solo_trial.py), hold the seed, photo crop, four-step opening, eight total steps and decoder fixed. Cross two ways to describe the direction of her back (toward a friend or toward the camera) with three endings (description alone, a moment later, or a moment later plus a request to reposition the visitors). For each of three seeds, count any extra foreground person, separate distant visitors and framing errors before considering likeness. Compare the friend / moment cell with WJ written4, and the friend / crowd cell with WH at seed 27012026. The trial saves the Krea stage alone.

The [finish wording test](finish_words.py) needs a completed WJ. It reads a saved generated scene and checks its SHA-256 digest and the identity file. The unchanged scene and identity portrait feed Klein directly. Only the instruction changes within each group. The two seed values change Klein noise, leaving Z noise fixed. Verify the replay on seed 27012026 before comparing. For sunset, add a smile sentence or describe raised cheeks and lip corners. For red leaves, first drop the red light phrase, then drop the warm flash phrase too. For the sofa, add either room light or a cue for hair and shadow by the eyes. Compare both local versions, with and without Z.

```bash
python3 scripts/alexlab/solo_trial.py --lab "$lab" --root "$lab/local" --batch WC --base-url "$url" --dry-run
python3 scripts/alexlab/finish_words.py --lab "$lab" --root "$lab/local" --batch WP --base-url "$url" --dry-run
```

### Where does the face drift?

Use the unaltered Krea frames from WJ and their WP edits. Keep the saved PNGs, status records, hashes and manifest paths. The appearance check compares only synthetic generated subjects with six held-out synthetic candidates. These stay local and outside training and reference inputs. See [the findings](FINDINGS.md#where-did-the-likeness-go) for the limits of this diagnostic.

~~~sh
python3 scripts/alexlab/stage_faces.py "$lab" WP WJ --reserve "$reserve" --out "$lab/stage-faces-wp.csv"
python3 scripts/alexlab/likeness_controls.py "$lab" WP WJ --reserve "$reserve" --out "$lab/control-id-wp.csv" --scales "$lab/control-scale.csv"
python3 scripts/alexlab/finish_identity.py --lab "$lab" --root "$lab/local" --batch WI --base-url "$url" --dry-run
python3 scripts/alexlab/finish_identity.py --lab "$lab" --root "$lab/local" --batch WL --base-url "$url" --dry-run
python3 scripts/alexlab/finish_identity.py --lab "$lab" --root "$lab/local" --batch WZ --base-url "$url" --dry-run
python3 scripts/alexlab/finish_adapter.py --lab "$lab" --root "$lab/local" --batch WLH --base-url "$url" --dry-run
~~~

* WI and WN keep the new scene and the wording chosen for it. They change the portrait at Klein seed 27012026 or 13042024. Supply the verified images from [persona_refs](../../assets/persona_refs) to the input directory under their original names. Compare the three single views together, then compare the three double views together. Only the two-image conditions mention both portraits. Use the duplicate portrait to control for the extra tokens. These runs stop at Klein.
* WL and WG load the exact WP Klein images for the first or second seed. They compare a codec round trip, five steps at .15, .20, .25 or .33 and nine at .25. The Z seed stays at 27012026. Verify the .33 replay against the old WP result. The off file in every case bypasses even the extra codec. Compare that with post at the same posting resolution. Use the same stage check above with WL and WG and a new CSV path.
* WZ, WZR and WZS compare DPM++ 2M SDE with the same sampler in a custom graph. First check whether these yield the same pixels. Vary only the extra noise coefficient, then test zero eta, then Euler. All use five steps and identical beta schedules within each comparison. WZ and WZS use .20 on the two different Klein seeds. WZR uses .33 on the first. The [sampler code](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/k_diffusion/sampling.py#L907-L939) changes both the deterministic update and the random term when eta changes. Setting only s_noise to zero keeps the update and the initial noise.
* WLH and WLN add the [selected Klein adapter](../../training/SELECTED_CHECKPOINT.md) to the same fixed scene, front portrait and edit instruction as WI and WN. The trigger is crossed with weights 0, .35 and .70. WLO applies the same design to the first seed from JA and J5. Verify the no-adapter controls separately.
* WTH, WTN and WTO use the generations from WLH, WLN and WLO respectively. WTI and WTR use WI and WN. Run the same `finish_adapter.py` command with the batch name substituted, using a Python environment with Pillow. Each of these only loads previously verified scene and identity PNGs, runs Light and saves the unchanged version for comparison. Check the RGB digest of the first frame across variants even when its embedded metadata changes.
* Each batch is 18 cases. Remove `--dry-run` only when ready to submit that batch to the single local ComfyUI server with caching disabled. Keep GPU headroom and the cooldown. The expected saving path under the server output directory is `$lab`.

The gallery also builds `likeness.html` when a relevant pair is available. It includes a controlled set of four synthetic Alex portraits under `review-persona` with verified file digests. Both photos show the same pixel window from the stored posts. The choices live in browser storage and can be exported as JSON. Choose likeness separately from the photographic impression in `first-look.html`. Toggling settings reveals the batch, variant, stage and seed. Pair keys include frame hashes, order and portrait setup. The viewer itself sends no requests outside the local files.

### Check one extra angle

Run both WI and WN as described above. Keep the 18 WP controls and generate the motion tables for WI and WN with the `post` stage included. With the verified six held-out Alex PNG files and their matching caption files, run the following. All measurements concern generated subjects.

~~~sh
python3 scripts/alexlab/angle_check.py "$lab" --reserve "$reserve" --out "$lab/angle-check.csv"
~~~

The [angle comparison](FINDINGS.md#did-the-second-angle-help-again) checks that only the second input and its horizontal crop offset changed for the main pairs. The six cases repeat for three alignment choices on the raw edit and the post. Summarise each of these separately.

### Compare the nearest and median likeness scores

The [reserve check](reserve_check.py) uses the WTH and WTO files, the six withheld synthetic Alex portraits and the two earlier control sets WLH and WLO. Keep the `motion-BATCH.csv` readings for all four batches at posting size. Generate each stage table separately with `stage_faces.py` above, naming them `stage-faces-wth.csv` and `stage-faces-wto.csv`. The command below checks paired pixel identity and reproduces the earlier medians before reporting alternative scores. It exports no faces or embeddings.

~~~sh
python3 scripts/alexlab/reserve_check.py "$lab" WTH WTO --reserve "$reserve" --out "$lab/reserve_motion.csv"
~~~

All motion columns give absolute changes between posts. The span for each signal is the larger of the two within-image ranges from repeated face crops. Use the same alignment throughout a summary and count each pair once. See [the results](FINDINGS.md#did-the-way-we-chose-the-reference-create-that-result) for the limits of this comparison.

### Hold the pose and give distant people room to move

The [regional scene experiment](scene_release.py) starts from the same three approved, clothed scene references used by WA. The first run uses the precise WA wording, including the phrase about a second photograph. MX and MN use the shorter ending on two other seeds. MR, MX and MN release the reference after three steps on the short branch. MS releases it after two.

At step five there are two proposals on the same latent grid. One used the photo on all five steps. The other switched to the written description earlier. A binary selection chooses the proposal at each position. The final three steps see the selected result and only the text. The short branch is also tested with and without the extra sampler boundary. Compare with the split version when asking what the mask changed. There is a single decode, followed by the usual posting copy.

~~~sh
python3 scripts/alexlab/scene_release.py --lab "$lab" --root "$lab/local" --batch MR --base-url "$url" --dry-run
~~~

Use the isolated study instance with caching disabled. Remove `--dry-run` to submit the 18 cases. Then verify the outputs, workflow and dimensions.

~~~sh
python3 scripts/alexlab/check_release.py --lab "$lab" --root "$lab/local" --batch MR --out "$lab/release-MR.csv"
~~~

The [audit](check_release.py) measures changes from the three full-frame controls inside the same fixed areas on each version. The regions are coarse and include some architecture. A strip along their edges stays out of that comparison. Edge readings compare grey differences across each proposed join with parallel offsets eight and sixteen pixels away. Architecture can fall on a boundary. Check the images before interpreting an edge. Positions were chosen manually for these three frames. They will miss an actor standing somewhere else.

#### Why are there extra people on the landing?

The [staircase trial](stair_people.py) separates a change of wording from a change of seed. It compares the long and short timing clauses with a third version that drops only the last sentence about moving visitors. It crosses all three with three scene seeds and two schedules. Confirm the engine is still on the same settings as MR and MX. Use the Python environment with Pillow and OpenCV for verification.

~~~sh
python3 scripts/alexlab/stair_people.py --lab "$lab" --root "$lab/local" --batch MC --base-url "$url" --dry-run
~~~

Remove `--dry-run` for the eighteen first renders. Replace it with `--verify` to check the graphs, file hashes, posting pixels and the four control cases against MR and MX. Count the far visitor above the diagonal, the bystanders on the right landing and any duplicate main subject separately. If two people overlap, flag the uncertain count. A change in the original upper visitor and a new crowd on the landing are different outcomes.

The original MC controls repeated the people counts and had small pixel differences. Strict verification reports this as a failure. Use `--verify --report-delta` to inspect all differences while still requiring unchanged files, inputs, graph structure and exact posting conversions. The fraction over 32 counts pixels with at least one channel differing by more than 32 out of 255. See [the results](FINDINGS.md#where-did-the-group-on-the-landing-come-from).

#### Do the different crowds survive Alex Light?

Select one six-frame set before editing and confirm the foreground person is unambiguous. The second pass reads the exact stored PNGs for `close` and `visitors` at each of the three locations. MHR reads MR, MHX reads MX, MHN reads MN, and MHS reads MS. In each pair the first test uses identical written instructions for Klein. The second uses the normal Alex Light automatic description. Both the Klein seed and the Z seed stay at 27012026. The manifest seed identifies the original Krea frame.

~~~sh
python3 scripts/alexlab/crowd_finish.py --lab "$lab" --root "$lab/local" --batch MHR --base-url "$url" --dry-run
~~~

Remove `--dry-run` for twelve Alex edits. The graph has no connection to the reference photo or the original scene sampler. The checks verify both native composites against their own masks and both posts against independent Lanczos copies. The visitor boxes include architecture and empty space. A changed pixel inside them can be a strand of the subject's hair. Review the masks before drawing conclusions.

~~~sh
python3 scripts/alexlab/check_crowd_finish.py --lab "$lab" --root "$lab/local" --batch MHR --out "$lab/heads-MHR.csv"
~~~

The [eyewear follow-up](crowd_eyewear.py) uses the exact two automatic plaza captions from MHR. It crosses the two original renders with both captions, with and without the words “and sunglasses”, at two identity seeds. It stops if the expected endings have changed. This avoids silently making a different comparison on a new installation.

~~~sh
python3 scripts/alexlab/crowd_eyewear.py --lab "$lab" --root "$lab/local" --batch MGL --base-url "$url" --dry-run
~~~

Remove `--dry-run` for one 16-case replay. Use the same mask and resize check with `--batch MGL` and a fresh CSV name. Verify the two automatic-caption controls against MHR before interpreting changes. The seed in the case name here is the Klein seed. Krea and Z stay at 27012026.

#### Check what a hair mask includes

The [hair test](hair_trial.py) uses a separate CPU installation with [as_inf_hair_boundary](../../custom_nodes/as_inf_hair_boundary) and as_inf_scene_lock. It needs the same verified detector and segmentation files as Alex Light. It loads existing generated renders and saved edits. The only change goes through the optional manual mask socket on Keep Scene. Leave the regular Light installation alone for the original behaviour.

~~~sh
python3 scripts/alexlab/hair_trial.py --lab "$lab" --root "$cpu" --batch HB --dry-run
python3 scripts/alexlab/hair_trial.py --lab "$lab" --root "$cpu" --batch HB
python3 scripts/alexlab/check_boundary.py --lab "$lab" --root "$cpu" --batch HB --out "$lab/boundary-HB.csv"
~~~

The CPU server listens on 127.0.0.1 port 18323. Use its base directory as `$cpu` and the parent of `$lab` as its output folder. HB tests the written instructions in MHR. HBK uses the same inputs before Z. HBT uses automatic descriptions. HBC checks the two seeds in WQ and HBP uses six TN frames. HBX and HBN require MHX and MHN. Each set has six originals with two alternatives apiece. The [checks](check_boundary.py) compare the originals to saved edits pixel by pixel, verify native protection and posting sizes, and stop if a mask grows. Inspect the mask as well as the final image. A bright strip covering someone else may still be connected to the subject.

#### Can a short break in the middle work better?

[Troeshestova et al.](https://arxiv.org/abs/2610.01681) interrupted image editing with a text-only interval and then brought the image back. The [authors' example](https://github.com/pbnc5r6/conditioning-switching/blob/main/examples/switching_9b.ipynb) uses Klein Base with 50 steps and guidance 4. Our [Krea variant](return_photo.py) has eight Euler steps, simple scheduling and CFG 1. It also removes General Edit and both types of photo conditioning together during the interval. This tests the idea with a different stack.

The six conditions below share sampler boundaries after steps 2, 3 and 5, even if the conditioning stays constant. Only step 1 adds initial noise. **Request** uses photo plus instruction. **Photo** uses photo plus a description of the intended result. **Words** uses that exact description alone, with the original Turbo weights. The intervals in the table start at 1.

| Variant | 1–2 | 3 | 4–5 | 6–8 |
|---|---|---|---|---|
| instruction | Request | Request | Request | Request |
| caption | Photo | Photo | Photo | Photo |
| stop | Photo | Photo | Photo | Words |
| return | Photo | Words | Photo | Photo |
| switch | Request | Words | Request | Request |
| long | Photo | Words | Words | Photo |

MI tests a blue dress, a bare face without sunglasses and a red dress. MU asks for another moment in each location. A 2 or 3 suffix selects the second or third scene seed. Check garment colour on both sleeves, both eyes, screenshot arrows, visitor arrangement, hand contact, rail continuity and any duplicate person. On the second task the reference clothing and accessories should stay. A single time step in Krea omits different amounts of noise depending on its position. Compare stop and long as two placements of three steps, not as equal physical perturbations.

~~~sh
python3 scripts/alexlab/return_photo.py --lab "$lab" --root "$lab/local" --batch MI --base-url "$url" --dry-run
~~~

Remove `--dry-run` for one 18-case batch. Use a fresh name from the trial list for a different seed or task. Each saved prompt describes the complete schedule.

The [plaza follow-up](plaza_timing.py) keeps the text fixed during every step. The MIP pilot stopped after one seed when the short edit changed the outfit on a pause. Its jobs remain available for auditing. Only MIF is runnable from the command line. It fixes a description of her outfit, hand and visible eyes, then adds a direct request to remove her sunglasses. Cross both prompts with three schedules. Use the photo for all eight steps, skip only step three, or finish without the photo after step five. Each combination uses the same three seeds. Inspect the hand and background even if the sunglasses vanish.

~~~sh
python3 scripts/alexlab/plaza_timing.py --lab "$lab" --root "$lab/local" --batch MIF --base-url "$url" --dry-run
~~~

#### Which part of the photo path changes the edit?

The [next comparison](late_paths.py) holds the full removal instruction and the first five steps constant. The [edit node code](https://github.com/lbouaraba/comfyui-krea2edit/blob/13ef60f20828949becada815d3cbc371eb5ccaab/__init__.py) sends the subject image to a latent reference path and to a vision-language encoder. The General Edit weights belong to the image model. Changing to the text-only model in the main workflow also drops these weights.

| Last three steps | General Edit | Aligned image tokens | Photo in instruction encoder |
|---|---|---|---|
| all | Yes | Yes | Yes |
| stop | No | No | No |
| adapter | Yes | No | No |
| latent | Yes | Yes | No |
| grounded | Yes | No | Yes |
| vision | No | No | Yes |

These are diagnostic configurations. In particular, General Edit was trained with image inputs. The test does not send aligned tokens into the model without General Edit. Dropping the photo from the instruction encoder also changes its chat template and token count. The branches share the same noise seed and sampler boundaries. Compare the first two rows with the corresponding direct removals in MIF before interpreting any other gap.

~~~sh
python3 scripts/alexlab/late_paths.py --lab "$lab" --root "$lab/local" --batch MFX --base-url "$url" --dry-run
~~~

Remove `--dry-run` to run a batch on the isolated study server. For each completed batch use the existing diagnostic tools and detector weights. Replace MIF with MFX on the second pass. Keep the two batches in separate folders.

~~~sh
b=MIF
python3 scripts/alexlab/eyewear.py "$lab" "$b" --out "$lab/glasses-$b.csv"
python3 scripts/alexlab/pose_check.py "$lab" "$b" --out "$lab/pose-$b.csv"
python3 scripts/alexlab/scene_match.py "$lab" "$b" --stages scene --out "$lab/$b-match.csv"
python3 scripts/alexlab/check_plaza.py "$lab" "$b" --out "$lab/plaza-$b.csv"
~~~

Check the wrists directly. Blank position readings mean a missing landmark. High side-patch counts can mean that bystanders were copied. The [audit](check_plaza.py) verifies both source programs and saved prompts, rejects cached results, checks the posting resize and reports small differences between repeat runs.

#### Compare a phone camera adapter with a DSLR adapter

The [Sogni camera comparison](https://blog.sogni.ai/blogs/krea2-film-loras/) pairs Lenovo UltraReal at 1.6 with Canon UltraReal at 1.0, separately and together. Its [catalogue](https://staging.sogni.ai/loras/krea2-lenovo-ultrareal) also suggests starting the phone model at 1.2. The [Canon author's own example](https://huggingface.co/Danrisi/Canon_UltraReal/blob/main/Krea2.json) uses RAW, extra adapters and a trigger. We hold the text fixed without triggers in the eight-step Turbo stage. This tests transfer to our workflow. The original, unmultiplied adapters match the Civitai version hashes for [3075606](https://civitai.com/api/v1/model-versions/3075606) and [3134717](https://civitai.com/api/v1/model-versions/3134717).

Use the isolated study instance with the model directory registered, caching off and six original input aliases in place. The command for the adapters below only checks local files. Without the verification flag it can also retrieve the two pinned files. Use the same verified first-frame files for the comparison with previous batches.

~~~sh
python3 scripts/alexlab/assets.py --models "$lab/scratch/models" --verify-only krea_lenovo krea_canon
python3 scripts/alexlab/camera_style.py --lab "$lab" --root "$lab/local" --batch KCA --base-url "$url" --dry-run
python3 scripts/alexlab/camera_style.py --lab "$lab" --root "$lab/local" --batch KCB --base-url "$url" --dry-run
~~~

Remove the dry-run flag for one batch at a time. KCA starts with the three MR scenes under five guided steps. KCB uses four as in WJ written4. For each scene, compare the untreated version, phone at 1.2, phone at 1.6, Canon at 1.0, both at the blog settings and phone at 1.6 only after photo guidance ends. The last condition changes three of eight predictions in KCA and four in KCB. Keep comparisons within a scene. All of these end before adding Alex.

~~~sh
python3 scripts/alexlab/check_camera_style.py --lab "$lab" --batch KCA
"$motion_python" scripts/alexlab/pose_check.py "$lab" KCA --out "$lab/pose-KCA.csv"
python3 scripts/alexlab/camera_edges.py "$lab" KCA --out "$lab/camera-edges-KCA.csv"
python3 scripts/alexlab/camera_edges.py "$lab" KCA --repeat --out "$lab/camera-repeat-KCA.csv"
~~~

Substitute KCB in all four commands for the second batch. The [audit](check_camera_style.py) compares base pixels with the old control and each alternative with its own new baseline. The repeat uses the same scene and seed from MR or WJ and checks the matched edges from the earlier take to the new baseline. Check the lead's apparent size, wrists, garment, background people, exposure and surviving shadow detail before interpreting differences in whole-frame tone or edge width. A wider shot can appear sharper just by changing how much of the room is visible.

The [paired edge check](camera_edges.py) uses the 960 × 1200 viewing size on native renders. It compares isolated transitions at the sides of each picture with similar direction, contrast and 15 × 15 surroundings. Two transitions must be each other's closest eligible match. The stricter comparison accepts a three-pixel radius and a 1.4× contrast ratio. The sensitivity check allows six pixels and 1.65×. Both use a 20° direction tolerance and neighbourhood correlation of at least .90.

Read **delta** as the median change in 15–85% transition width in pixels, keeping one median per 32 × 32 cell. Positive means broader. Read both coverage fractions, the count on each side and the number of cells. Fewer than 40 points or four cells yields no width comparison. Changing the object, enlarging it or blurring away an edge can make it unmatchable. A repeated rail can match by chance. The side bands can include a person. None of these statistics ranks photographs by realism.

To compare the two pinned LoRAs, [camera_weights.py](camera_weights.py) computes the Frobenius inner product between their raw low-rank updates, without expanding large dense weights. Use an environment with NumPy and safetensors. No checkpoint is changed.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 scripts/alexlab/camera_weights.py "$lab/scratch/models"
~~~

The [staircase repeat](camera_visitors.py) varies only the last sentence, the seed and whether the same phone adapter is applied throughout, at the end or never. This tests the interaction between words about visitors and the presence of people on the right landing. Hold the sentence about a second photograph fixed. Run after KCA to compare its three controls.

Substitute KCD for KCC to run the sunset test after KCB. That repeat replaces “with her back to her friend” with “with her back to the camera”. Both versions specify an empty beach and keep the original guidance for four steps. Only the phone model at 1.6 is in the timing test. Record how many other people appear and whether clothing repeats. A facial landmark detector can miss a second person who faces away.

~~~sh
python3 scripts/alexlab/camera_visitors.py --lab "$lab" --root "$lab/local" --batch KCC --base-url "$url" --dry-run
~~~

Remove `--dry-run` for one 18-frame batch. Use `--verify` to check the graphs and controls offline with OpenCV and NumPy. Compare the upper window, right landing, handrail and screenshot arrow separately. A pose detector can miss distant people in shadow.

#### Test eye contact on existing synthetic heads

The [gaze trial](gaze_trial.py) uses three Alex outputs from earlier runs and checks their exact file hashes. It is an experiment on private saved crops. The [author's workflow](https://huggingface.co/eric-venti-seeds/Eyes_Direction_Lora_Flux2Klein9B/blob/main/workflow/Eyes_direction_flux_2_klein_9b.json) supplies the encoder, sampler, seed and conditioning order. This experiment takes a fixed square around each head and uses a 1024 × 1024 canvas. The three targets have the same red disc and black frame as the [author's control](https://github.com/eric-venti-seeds/Eyes_Direction_Lora_Control/blob/main/nodes.py). They are supplied as PNGs so no additional plugin is needed.

Use the isolated AlexLab server with caching off. The pinned `klein_eyes` adapter, `klein_te8` encoder, Klein 9B and Flux 2 VAE must already be present. The preparation command copies the three verified private files and writes the three targets only if absent. For a different data set pin new input hashes and crop coordinates first.

~~~sh
python3 scripts/alexlab/gaze_trial.py --lab "$lab" --root "$lab/local" --batch GZ --base-url "$url" --dry-run --prepare
~~~

Omit both final flags to run. The first six cases compare a direct request, a centre target with no adapter, that target at weights 0.5 and 1, and left and right targets at 1. Repeat on the other two heads. The centre and side versions at weight 1 differ only in the second reference. The direct request changes both wording and inputs. The square output stays separate from the input photo. See the [perceptual caveat](https://pmc.ncbi.nlm.nih.gov/articles/PMC6124122/) before interpreting iris coordinates as eye contact.

Verify the saved prompts, control PNGs and crops before any transfer. The motion environment needs the existing Face Landmarker and YuNet checks. The PNG validator also accepts different zlib encodings of identical scan lines and checks the actual file digest against each recorded job. Keep the CPU server isolated with the feature study nodes and use the exact same lab directory.

~~~sh
"$motion_python" scripts/alexlab/check_gaze.py "$lab" GZ --out "$lab/gaze-GZ.csv"
python3 scripts/alexlab/gaze_post.py --lab "$lab" --root "$cpu_root" --batch GB --base-url http://127.0.0.1:18323 --dry-run
~~~

The dry run stages verified copies of the input and intermediate images. Remove the final flag to queue 18 CPU jobs. Each saves the whole input, the selected region and the result. Three controls test resampling. The guide without its adapter produced red eye marks and is excluded from transfer. Check the direction both in the crop and at normal viewing size.

~~~sh
python3 scripts/alexlab/check_gaze_post.py --lab "$lab" --root "$cpu_root" --batch GB --out "$lab/gaze-post-GB.csv"
~~~

The [results](FINDINGS.md#can-alex-look-at-the-camera-without-turning-her-head) include all unchanged cases. GZ2 and GB2 reserve another edit seed on the same three pictures.

### The mouth, the light and the edit

WQ, WQE and WQS reuse the three generated WJ scenes and both WP identity seeds. Each has one unmodified prompt per combination. The Z finish remains at .15. WQ compares a general instruction with a description of a specific shadow. WQE names a visible feature, either alone or with that shadow. WQS names two areas and their relative brightness. Use WZM for the existing sampler comparison at Light's .15 setting.

~~~sh
python3 scripts/alexlab/finish_cues.py --lab "$lab" --root "$lab/local" --batch WQ --base-url "$url" --dry-run
python3 scripts/alexlab/finish_cues.py --lab "$lab" --root "$lab/local" --batch WQE --base-url "$url" --dry-run
python3 scripts/alexlab/finish_cues.py --lab "$lab" --root "$lab/local" --batch WQS --base-url "$url" --dry-run
python3 scripts/alexlab/expression_mix.py --lab "$lab" --root "$lab/local" --batch WQM --base-url "$url" --dry-run
python3 scripts/alexlab/finish_identity.py --lab "$lab" --root "$lab/local" --batch WZM --base-url "$url" --dry-run
python3 scripts/alexlab/z_words.py --lab "$lab" --root "$lab/local" --batch WZP --base-url "$url" --dry-run
python3 scripts/alexlab/z_words.py --lab "$lab" --root "$lab/local" --batch WZN --base-url "$url" --dry-run
~~~

WZP and WZN follow up on a [report about the empty Z prompt after Qwen editing](https://www.reddit.com/r/comfyui/comments/1qktz3i/why_cant_i_get_better_results_from_qwen_image/). These trials use the same three Klein outputs as WL and WG, respectively. Compare empty text with the single word “realism” at .10, .15 and .20. Both use the text encoder. Check the word controls at .15 and .20 against the earlier mild and low finishes and compare every result to its own earlier edit. The seed of the Alex edit changes between groups. The Z seed stays fixed.

WQM is a separate test on the sunset scene. The [regular dual guide](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy_extras/nodes_custom_sampler.py#L849-L902) combines two Klein predictions at each of four steps. The first uses the sentence calling out teeth, the second has the same edit instruction without that sentence. Set the second guidance scale to one. The combined prediction is the second plus the selected fraction of the difference from second to first. Compare zero and one with WQE plain and feature before interpreting intermediate edits. The preview displays the common wording. The saved graph and result parameters have both complete instructions. The four alternatives after the five mixtures each use a single instruction.

The [lightness check](check_shade.py) needs the two face parsers in the private lab. It checks every generated starting frame against the original three BGR pixel digests before reporting results. For another shot, inspect the frame and choose new patch centres, radii and checksums. Legitimate regenerations that look similar can fail this strict test. Run only on completed batches.

~~~sh
python3 scripts/alexlab/check_shade.py "$lab" WQ --out "$lab/shade-audit-WQ.csv"
~~~

[Measure the gap](lip_check.py) between the lips, opening area, jaw, smile and local brightness separately. Use the same environment, verified face landmark task and YuNet model as [the motion check](motion.py). Supply the private lab directory containing the trials listed in the script. The first command reads only the selected generated stages. The second uses the same RGB hash order and the limited visual labels. For new frames pass `--extra` and the generated trial names to the first command with a fresh CSV path, then review those separately.

~~~sh
python3 scripts/alexlab/lip_check.py "$lab" --out "$lab/mouth-first.csv"
python3 scripts/alexlab/lip_rules.py "$lab/mouth-first.csv"
~~~

### How much detail belongs behind the person?

For the indoor scene check what the first pass does to the pet and the dark cushion. The reference stays fixed in WD. Three descriptions (short, none and specific fur and fabric) cross the focus wording with three seeds. In BKH each of the four original indoor posts and two outdoor controls is unchanged, processed with focus scale 2.4 or processed at 4. Use the same CPU study server as in the focus experiments for BKH. Compare against the input from WJ before a human review. WD is a new first-stage render on the GPU.

~~~
python3 scripts/alexlab/focus_trial.py --lab "$lab" --root "$lab/scratch/FocusCPU" --batch BKH --suite home --dry-run
python3 scripts/alexlab/focus_pairs.py "$lab" BKH --out "$lab/planes-BKH.csv"
python3 scripts/alexlab/solo_trial.py --lab "$lab" --root "$lab/local" --batch WD --suite home --base-url "$url" --dry-run
~~~

[Check the room detail](check_room.py) at the source's width of 676 and at posting width. The first experiment changes text. The next two change a specific region of three generated pictures. For those experiments keep WJ and WL. [WDX and WDZ](room_detail.py) take the final native image as context, then copy changes only into a rectangle covering the dog and cushion. The boundary of the mask has a 22-pixel margin. This is separate from changing where Krea places the reference. Never use the fixed rectangle on another scene. The full proposed redraw is saved for diagnostics only.

~~~
python3 scripts/alexlab/check_room.py "$lab" WD --out "$lab/room-WD.csv"
python3 scripts/alexlab/assets.py --models "$root/models" realvisxl5 --verify-only
python3 scripts/alexlab/room_detail.py --lab "$lab" --root "$root" --base-url "$url" --batch WDX --checkpoint "$root/models/checkpoints/RealVisXL_V5.0_fp16.safetensors" --dry-run
python3 scripts/alexlab/room_detail.py --lab "$lab" --root "$root" --base-url "$url" --batch WDZ --dry-run
python3 scripts/alexlab/check_room.py "$lab" WDX --out "$lab/room-WDX.csv"
python3 scripts/alexlab/check_room.py "$lab" WDZ --out "$lab/room-WDZ.csv"
~~~

The [RealVisXL V5.0 card](https://huggingface.co/SG161222/RealVisXL_V5.0) gives settings for a second pass after enlargement. Here the frame stays at 1024 × 1280. WDX uses 25 DPM++ 2M steps, Karras, CFG 4 and denoise 0.25, 0.30 or 0.40, including a stronger setting outside the card's suggested range. WDZ uses the existing five-step Z-Image Turbo finish at 0.15, 0.25 or 0.33. Both have an encode and decode control, a short description, a more detailed description and an empty prompt. The check verifies the input and the untouched exterior at native size. The right edge of the frame contains both the dog and other materials. Its detail statistics do not measure naturalness.

[Measure the finish](finish_detail.py) separately from face similarity. These commands require the pinned parsers in scratch/masks. The first uses free face crops. The second keeps the crop fixed to the pre-Z edit and intersects both masks on both images. The detail file reports different bands of L* at native resolution. Each band is the difference of consecutive versions at Gaussian standard deviations 0, 0.8, 2, 5 and 12 pixels. The residual after 12 is the coarse component. For the original 27 comparisons, use WJ and WP and exclude the three first-seed WP replays that end with `-27012026-original`. Treat WTH as a separate sample. See the [limitations](FINDINGS.md#the-face-could-look-more-real-with-less-fine-contrast).

~~~
python3 scripts/alexlab/face_contrast.py "$lab" WJ WP WL WTH --stages identity texture --out "$lab/contrast-raw.csv"
python3 scripts/alexlab/finish_detail.py "$lab" WJ WP WL WTH --out "$lab/detail-raw.csv"
~~~

### Can exposure be corrected without redrawing the face?

[Face Light](../../custom_nodes/as_inf_scene_lock/face_light.py) compares a generated scene to the completed edit of that same picture. It expects two 8-bit-equivalent images, one per input, the same size, with a single lead face. Feed the newly generated Krea frame to scene, the edit to edited. The second and third outputs expose the support mask and a status message including reasons for skipping frames. No identity-matching model is used here. Inspect the skin near the glasses, lips and hairline before choosing an amount.

Install the research copy of `as_inf_scene_lock` on a CPU-only ComfyUI test instance. The optional node uses the existing verified YuNet file and [resnet18_v2.onnx](https://github.com/yakhyo/face-parsing/releases/tag/weights) in `models/alexlab`. Both files are verified by SHA-256. The independent audit reads the same YuNet file in `$lab/tools` plus `segformer_b0.onnx` in `$lab/scratch/masks`. See [eyewear.py](eyewear.py) for the pinned files. Review the [upstream repository and training data terms](https://github.com/yakhyo/face-parsing) before reuse. Keep the tested ONNX files in the local study.

~~~sh
python3 scripts/alexlab/face_light_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --suite new --batch FH --dry-run
python3 scripts/alexlab/face_light_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --suite repeat --batch FR --dry-run
python3 scripts/alexlab/face_light_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --suite words --batch FW --dry-run
python3 scripts/alexlab/face_light_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --suite new --axes --batch FX --dry-run
python3 scripts/alexlab/check_face_light.py "$lab" FH FR FW FX --out "$lab/light-audit.csv"
~~~

Point `$cpu` to that instance's base directory and `$cpu_url` to its loopback URL. Each suite reads the exact earlier inputs listed in [face_light_trial.py](face_light_trial.py). The dry run stages and checks inputs only. Run the audit after the four completed suites. Contact sheets and blind review use the same local gallery command. The gallery preserves skipped frames for inspection and omits the corresponding no-op comparisons from blind review.

### Does broad shading still follow the face?

Install the research copy of [as_inf_skin_response](../../custom_nodes/as_inf_skin_response) beside `as_inf_scene_lock` on the same isolated CPU instance. LS, LSA and LSF take WQ's six unchanged Light controls. Each compares three variants, crossing three first renders with two seeds of the identity edit. Local measurements only use generated frames. Check `source` for the lighting guide, `scene` for the previous Light result, `mask` for adjustment coverage and `post` for the adjusted image at 1080 × 1350. The final mask includes lips and eyes, and can affect stray hairs. These experiments do not change the default workflow.

~~~sh
for batch in LS LSA LSF
do
  python3 scripts/alexlab/shade_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --batch "$batch" --dry-run
done
# Run again without --dry-run to submit to the CPU instance. Verify finished runs.
python3 scripts/alexlab/check_face_light.py "$lab" LS LSA LSF --out "$lab/light-audit-pair.csv"
~~~

Use LSC, LSD and LSE for the agreement test. Repeat with LSG, LSH and LSJ for the comparison with extra shadow protection. LSC and LSG require the WQ controls, LSD and LSH use WTO and TN, and LSE and LSJ use TH and a second seed of TN. The second group repeats the cautious setting exactly. The final script checks those repeat pixels and counts pixels near black before and after the posting resize.

~~~sh
for batch in LSC LSD LSE LSG LSH LSJ
do
  python3 scripts/alexlab/shade_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --batch "$batch" --dry-run
done
# As above, submit without --dry-run. Keep the existing outputs.
python3 scripts/alexlab/check_face_light.py "$lab" LSC LSD LSE LSG LSH LSJ --out "$lab/shade-results.csv"
python3 scripts/alexlab/check_limits.py "$lab" --out "$lab/light-limit.csv"
~~~

### How much does skin detail alone change a generated face?

Use the same CPU study checkout and weights as Face Light. Install [the separate study node](../../custom_nodes/as_inf_skin_response) beside `as_inf_scene_lock` and enable both in the study server. The first test requires WL's mild (0.15) outputs. HZB uses WL's original (0.33) finish. HTB and HCB require WTH and WTO. Only use the matching 1088 × 1360 Klein and Z decodes for one synthetic picture. The runner verifies their manifests and stages fresh inputs. A mask from the unaltered edit controls every composite. The node only processes one aligned pair at a time.

~~~sh
python3 scripts/alexlab/contrast_trial.py --lab "$lab" --root "$cpu" --base-url "$cpu_url" --batch HKB --dry-run
python3 scripts/alexlab/check_contrast.py "$lab" HKB --reserve "$reserve" --out "$lab/skin-hkb.csv"
~~~

Remove `--dry-run` to run a fresh batch before checking its output. Supply the same six withheld Alex portraits as the other stage comparisons. Use an unused CSV name. HK was the experimental control with a moving mask. HKA additionally checks its native layer against HK. HKA, HZA and HTA predate the extra eye protection. The B runs stand alone and include eye protection.

### Can a portrait take over after aligned scene steps?

[The aligned portrait trial](aligned_portrait.py) joins the original aligned General Edit V2 opening to the [ReID](https://huggingface.co/yijunwang2/krea2-reid) portrait in one eight-step render. Keep the 1024 × 1280 resolution and FP8 encoder for the J2 control. Compare the plain text tail, portrait plus text and the same portrait plus the scene in the vision encoder. Only the portrait enters the reference latent in the last two. The same image VAE decodes once at the end. The control file is a small enlargement to 1080 × 1350.

~~~sh
python3 scripts/alexlab/aligned_portrait.py --lab "$lab" --root "$lab/local" --batch WA --base-url "$url" --suite written --dry-run
python3 scripts/alexlab/aligned_portrait.py --lab "$lab" --root "$lab/local" --batch WB --base-url "$url" --suite short --dry-run
~~~

The written trials have the J2 scene descriptions. The short trials supply the same brief instruction to the three scenes in the opening. The Alex-only and Alex-plus-scene instructions then differ in how they identify the inputs, so use the written trials to isolate the extra scene image.

### Can coarse colour survive a new take?

CN and CO adapt [Colorful-Noise](https://arxiv.org/abs/2605.00548) to Krea Turbo. [The released implementation](https://github.com/Nadavc220/colorful_noise/blob/main/utils.py) uses a radial percentile and SDXL. Here the VAE guide goes through Krea's own Wan latent normalization. The [noise node](../../custom_nodes/as_inf_scene_lock/colour_noise.py) selects whole rings of spatial frequencies from the true FFT bins, maintaining conjugate symmetry even on an even-size grid. It runs once at initialization, on CPU, across the 16 channels. The same 4∶5 photograph also stays in the vision encoder. CN keeps depth on all eight steps. CO leaves it off.

| Setting | Fraction of bins | Gain on the reference |
|---|---:|---:|
| Plain | 0 | 0 |
| Remove the low band | .015 | 0 |
| Weak | .015 | .05 |
| More | .015 | .15 |
| Wide | .125 | .05 |
| Photo setting from the paper | .125 | .20 |

Use the plain result to check the switch to a custom sampler against DV brief100 and VE short. A gain of zero with a nonzero fraction removes signal. The bypass requires a zero fraction. The [block comparison](blocks.py) uses 80 equal regions and computes average absolute lightness error and the average distance in the a*, b* plane. Colours are converted to Lab individually before taking cell means. Also check edges, pose and matched side tiles. Copying can give perfect numbers here. Changes in layout, clothing and light can all increase them.

~~~sh
python3 scripts/alexlab/depth_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch CN --suite colour --width 1088 --cooldown 35 --dry-run
python3 scripts/alexlab/depth_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch CO --suite no_depth --width 1088 --cooldown 35 --dry-run
python scripts/alexlab/blocks.py "$lab" DV VE CN CO --out "$lab/blocks-colour.csv"
~~~

### Do candid or diversity adapters help the action?

UP uses the same three everyday activities as AW, [UNPOSED](https://civarchive.com/models/3059356?modelVersionId=3481276) at 0 and 1, each paired at identical seed and sampling settings. Euler and simple isolate the adapter against AW. The next pair uses Euler ancestral with beta57. The last adds a flow shift of 6, one interpretation of the creator's example. No trigger word. The shared demo has another aspect ratio and seed. Judge the contact between hand and object as well as whether the model looks into the lens.

SD follows the [SDA author's](https://huggingface.co/F16/krea2-turbo-sda) recommendation of two early steps with six regular steps. Both arms split at the same place. Inspect the off arm against AW before interpreting it. Keep the three original seeds matched. Variation in layout across seeds and success of the requested action are two separate outcomes.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" sda unposed
actions=(--base-url "$url" --output "$(dirname "$lab")" --scenes shop bakery kitchen --width 1088 --seconds 4800 --limit 18 --cooldown 35)
python3 scripts/alexlab/experiment.py "${actions[@]}" --batch UP --suite unposed --seeds 27012026 --dry-run
python3 scripts/alexlab/experiment.py "${actions[@]}" --batch SD --suite diversity --seeds 27012026 13042024 31102025 --dry-run
~~~

### Three different snapshot adapters

CS uses the AW action sentence and seed on the same plain Krea Turbo graph. One short screening across three scenes. Bare, [Realistic Snapshot Krea 0.5](https://civarchive.com/models/2268008?modelVersionId=3084537) at .85, [Casual Snapshot V2](https://civarchive.com/models/2790570?modelVersionId=3371956) at .85, the V2 trigger by itself, the same V2 weight plus the trigger and [Mobile Snapshot V2](https://huggingface.co/RunningHubAI/rh-krea2-mobile-snapshot-v2-lora) at .7. The first two weights match the hashes of Civitai versions 3084537 and 3371956. The 1.5 recommendation on the first page belongs to a later retrain. The two .85 weights are starting values chosen for this test. [Candid Amateur iPhone](https://civarchive.com/models/3012015?modelVersionId=3512791) is a fourth adapter, omitted here. Its official file endpoint required sign-in.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" snapshot05 casual2 mobile2
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch CS --suite snapshots --scenes shop bakery kitchen --seeds 27012026 --width 1088 --limit 18 --seconds 4800 --cooldown 35 --dry-run
~~~

### Is extra facial texture visible at phone size?

SK and SKB start from the checked One Take export with no scene and the same Alex crop. [Seedra's RealSkin card](https://huggingface.co/SEEDRAAI/Krea-2-LoRA-RealSkin) gives a trigger, two strength suggestions and two failure modes. Check for overstated spots and letters on clothing at each distance. This is a separate adapter from Natural Photography. Use the same bakery, wardrobe and seed for each row, and count visible person duplicates. The three camera descriptions are different by design. Check the measured face size before attributing any change to distance. The control for the selfie row in SK should reproduce OS at the same seed and wording.

The six conditions cross zero, .75 and 1 with the trigger absent or present. Only SKB uses ancestral Euler with Beta(.5,.7). Both suites use the existing 4∶5 canvas and the assigned Alex portrait. The author's previews use additional processing. These tests avoid that extra variation. Neither suite changes the saved control panel.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" realskin
for sample in SK:skin SKB:skin_beta
do
    python3 scripts/alexlab/one_trial.py --base-url "$url" --root "$lab/local" --lab "$lab" --batch "${sample%:*}" --suite "${sample#*:}" --cooldown 35 --dry-run
done
~~~

### RES samplers with one photograph

RS compares the VE short instruction with Euler and LCM on simple, then res_multistep and res_2s on simple and bong_tangent. Use the same [RES4LYF version](https://github.com/ClownsharkBatwing/RES4LYF/tree/56e44755d866c87ff9cb4b6608c8e42155db6ecc). [AIFLUX](https://app.aiflux.dev/blog/krea-2-best-samplers) recommends one combination for quality and the other for speed. The local comparison crosses the two controls. The number of model evaluations can differ even at eight steps. Time includes temperature pauses and can include model loading.

~~~sh
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch RS --suite res_samplers --scenes beach stairs plaza --seeds 27012026 --width 1088 --limit 18 --seconds 4800 --cooldown 35 --dry-run
~~~

### Noise in the solver and direction of image features

ET tests the [dpmpp_2m_sde comparison](https://github.com/fblissjr/krea-explorations/blob/main/docs/krea2_inference.md). Each setting reuses the same scene, instruction, schedule and seed as RS. The four midpoint trials vary eta from 0 to 1. The Heun trial matches the 0.5 midpoint arm. CPU Brownian noise is explicit, with s_noise 1. Compare framing as well as texture. The Euler control uses the standard KSampler node.

ST checks the [Krea 2 Steer image directions](https://github.com/Atlas3DSS/ComfyUI-Krea2-Steer/tree/5710e6267926bb6a92cd5db525aa2fb781283a91). Both were fitted on BF16. The experiment asks if they transfer to the FP8 photo encoder setup. No text bias, LoRA or chaining. Each of the two published directions is applied separately at ±0.30 across the 28 blocks. One extra negative blur trial is restricted to sigma ≤ 0.6. With eight Euler steps, simple and shift 1.15 that selects steps 7 and 8. Positive detail can increase noise and make faces darker. Inspect the same eyes, skin, edges on either side of the person, dark walls and phone-size view.

The [optional adapter](steer_probe/__init__.py) loads only the two measured files. [Preparation](prepare_steer.py) verifies the four upstream SHA-256 digests, including Python and the MIT licence. Supply a checked local copy with `--local /path/to/ComfyUI-Krea2-Steer` to avoid network access. Set `core` to the isolated research installation, add `alexlab_steer` to its node whitelist and restart it before running ST.

~~~sh
python3 scripts/alexlab/prepare_steer.py --core "$core"
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch ET --suite eta --scenes beach stairs plaza --seeds 27012026 --width 1088 --limit 18 --seconds 4800 --cooldown 35 --dry-run
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$(dirname "$lab")" --batch ST --suite steer --scenes beach stairs plaza --seeds 27012026 --width 1088 --limit 18 --seconds 4800 --cooldown 35 --dry-run
~~~

### Krea 2 Omni on generated scenes

These are separate experiments. Use the independent study environment. The base is the J2 beach and plaza at five and the staircase at four, each with scene seed 27012026. This lets you inspect the first generated frame before comparing the identity edits. Use the three 1024 px synthetic portraits from `assets/persona_refs` in the input directory under their original names.

The [Omni v1 node](https://github.com/cebeuq/krea-2-omni/blob/main/comfyui/krea2_omni/__init__.py) has its own layout for reference tokens. Use the file at commit `4c762f6d48ea797940e0e8919602708a697208db` as `custom_nodes/krea2_omni/__init__.py` in the study server. Its SHA-256 is `ae7a815ae09a38fe12f0d4c617beb38d40e20199aae826eccc928a7036a321ea`. Whitelist `krea2_omni` if you start that server with custom nodes disabled. Keep this third-party code and the adapters outside the project. Verify their current terms before any deployment.

```sh
python3 scripts/alexlab/assets.py --models "$root/models" turbo krea_text krea_vae omni larp_real larp_trim
python3 scripts/alexlab/omni.py --root "$root" --lab "$lab" --base-url "$url" --batch OM --suite identity --dry-run
python3 scripts/alexlab/omni.py --root "$root" --lab "$lab" --base-url "$url" --batch OR --suite retake --dry-run
python3 scripts/alexlab/omni.py --root "$root" --lab "$lab" --base-url "$url" --batch OD --suite direct --dry-run
python3 scripts/alexlab/omni.py --root "$root" --lab "$lab" --base-url "$url" --batch OG --suite eyewear --dry-run
```

The dry run verifies and stages the earlier PNG files. Remove `--dry-run` only when ready to submit. OM compares one or three portraits, the two additional adapters on the [release page](https://huggingface.co/cebeuq/krea-2-omni-v1), and the head crop. Giving the model more views also reduces its area allowance per image. OR varies the scene placement and number of portraits. The new-picture condition changes the prompt and the input order to follow the method's own format. The grid and shifted pair share the same words. Neither experiment uses the original screenshot as the scene to edit.

OD supplies the original 4∶5 reference from A in place of the first scene from J2. Only the shifted and new-picture modes are used. Compare the same named outputs of OR and OD. The source render in A was saved at 1280 × 1600, so the node resizes the input in OD. The test compares two practical paths with their respective resizes. OG keeps the J2 scene and varies wording for the two outdoor cases. Compare to OM one and three on the same initial conditions.

### Accessory checks

```sh
python3 scripts/alexlab/eyewear.py "$lab" E OM --install --stages identity --out "$lab/glasses.csv"
python3 scripts/alexlab/eyewear.py "$lab" JA J5 K --out "$lab/other-glasses.csv"
```

The first command downloads two [yakhyo parsers](https://github.com/yakhyo/face-parsing/releases/tag/weights), checks both hashes, and uses OpenCV 5 on CPU. Omit `--install` for local checks. The outputs are the area of class 6 around the eyes divided by the estimated box area of the central face. The crop is only used for measurement. E was the calibration set. Mark over 0.04 in both columns for review as likely eyewear. Inspect disagreements, transparent frames, absent detections and crowded shots manually. The models share a labelling convention and can share mistakes. This check does not tell us if the frames, tint or expression stayed the same. Files named source and reference are excluded.

Each case saves the exact input hashes and the conditioner description including reference sizes in `result.json`. Check the 4∶5 dimensions and layout there. At the default 1024 × 1280, the Omni area setting is 1.25 in units of 1024². The identity pass uses eight Euler steps, simple, CFG 1, fixed seed and FP8 Turbo. The edit adapter has strength 1. The source remains available in the gallery to judge the cumulative difference.

### Test eyewear and head angle on the generated scene

TB is the new run of the browser-export check in a limited memory scope. The previous uncapped attempt ended with a host memory failure during the third case. Do not mix individual stages from the two runs. Keep the four TB source scenes and their caption outputs. TX requires those files and the two local synthetic portraits used by TP must be in the same input directory as the frontal reference. The output of TQ is local JSON with five text answers per case under `meta/captions/TQ`. No portrait crops are saved. The TQ input list also uses J2, J3 and L. The two ambiguous cases are listed in skipped.json.

~~~sh
# Pass the base URL of the isolated server into each command.
python3 scripts/alexlab/visible_details.py --root "$root" --lab "$lab" --base-url "$url" --batch TX --dry-run
python3 scripts/alexlab/observe.py --root "$root" --lab "$lab" --base-url "$url" --batch TQ --cooldown 22 --dry-run
python3 scripts/alexlab/pose_trial.py --root "$root" --lab "$lab" --base-url "$url" --batch TP --dry-run
~~~

For the optional diagnostic we used a separate Python 3.12 environment with mediapipe 0.10.32, numpy 2.2.6, opencv-contrib-python 4.13.0.92 and scipy 1.16.3. Download the [model bundle](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) into the local lab at `scratch/masks/face_landmarker.task`. The script checks its SHA-256 and uses the same detector as the scene compositor. It accepts a generated stage name and ignores all source photographs.

~~~sh
python3 scripts/alexlab/motion.py "$lab" TX TP --out "$lab/motion-plaza.csv" --stages scene identity final
~~~

### Reading the face in the generated scene

[New Take Details](new-take-details.json) adds a choice to the Alex step. The first take and the inspiration loader are unchanged. Use the same setup as New Take with the updated [scene nodes](../../custom_nodes/as_inf_scene_lock). Keep the original open for comparisons.

* **Check eyewear** asks the local vision encoder whether dark, clear or no lenses are visible in the first take. This is the initial setting.
* **Head and eyewear** also reads a square view of the main head for direction, expression and accessories. The editor still sees the entire picture. With two comparably large faces it can ask for manual review.
* **Outfit only** repeats the older caption. **Manual** skips these extra questions. Text in the identity details field replaces all automatic finish details. Use the request on the left for scene changes. If you ask for sunglasses to come off, check that they have gone from the first take.

To reproduce the integrated test, follow the export steps for TB and add `--subject 'check eyewear' --schema scripts/alexlab/detail_nodes.json` to the graph builder. Use filenames beginning with `export-detail-` in place of `export-take-` for the four API exports including generic with no photo. The three edits per scene share both seeds. The third edit adds the optional Z pass.

~~~sh
python3 scripts/alexlab/take_trial.py --root "$root" --lab "$lab" --base-url "$url" --suite detail --batch TH --scenes beach plaza stairs generic --dry-run
~~~

### Check which way Alex faces

The two prompts in each TG pair describe exactly the same outfit from a fixed, generated scene. One adds the direction of the nose in the picture. The distance from the nose landmark to the line through the midpoints of the eyes and mouth gives a coarse direction in units of eye separation. A weak, inconsistent or ambiguous observation abstains. Use the same detector on three sizes and mirrored copies. This does not measure gaze. See the [landmark interface](https://github.com/opencv/opencv/blob/5.x/modules/objdetect/include/opencv2/objdetect/face.hpp) and [tests of spatial language](https://aclanthology.org/2025.acl-long.568/).

Use the completed bakery and plaza frames from TB and the bus frame from L. This is a separate study of an edit cue, with hand-written clothing prompts and the front identity portrait throughout. There are two turns to picture left and one to picture right. Score the absolute change from the first head angle against the paired no-cue edit. Check direction, visible lenses, expression, resemblance, seams and bystanders independently.

~~~sh
python scripts/alexlab/turn_trial.py --root "$root" --lab "$lab" --base-url "$url" --batch TG --dry-run
python scripts/alexlab/direction.py "$lab" "$lab/motion-TG.csv" --out "$lab/dir-TG.csv"
~~~

The second command is an offline audit after render and motion analysis. It deduplicates identical first takes. Use another motion CSV to check the cue on another collection.

TN adds an observation of the mouth opening, how much of the upper teeth should be visible and the lip corners where relevant. It then changes just the portrait to the smiling view. Compare with TG nose in this order. Keep the manually written mouth states tied to the same three first takes.

~~~sh
python scripts/alexlab/turn_trial.py --root "$root" --lab "$lab" --base-url "$url" --batch TN --suite expression --dry-run
~~~

#### Time the reference signal

[RefGAP, table 20](https://arxiv.org/abs/2609.35708) reports a tradeoff on a four-step Klein editor. Applying the authors’ correction after the first step recovers some pose accuracy at a cost in identity similarity. Their appendix describes 25 layers. The local 9B checkpoint has eight double and 24 single blocks. These trials test a simpler, fixed attention bias in the last 16 blocks. They do not reproduce the paper's online estimation, masks or calibration.

OA holds the TG nose instruction, two references and Euler schedule constant. Score all the variants on the three fixed scenes. Inspect object boundaries near hair and neck, gaze, mouth opening, reflections, lens presence and exposure. Compare angle and expression error, then the score on held-out Alex portraits. Check the original and the zero bias controls separately because attention can use different implementations with and without a mask. Larger similarity gains alone are insufficient.

~~~sh
python scripts/alexlab/turn_trial.py --root "$root" --lab "$lab" --base-url "$url" --batch OA --suite odds --seeds 27012026 --dry-run
~~~

The [hook](../../custom_nodes/as_inf_scene_lock/odds.py) adds the logarithm of the selected ratio to the second reference's key logits for all queries in the test blocks. It does not scale K or V directly. An odds ratio of two means twice the pre-normalisation weight for that group given the same queries and keys. It does not double overall reference influence. Four nonzero conditions apply it on all four steps, the first only or the last three, or weaken it on the first step only. A 1 × 1 × 1 × key-count mask broadcasts over heads and queries. Use standard ComfyUI PyTorch attention and the two-reference Klein 9B path without a reference cache. Restart after adding the new study node.

### Compare optional head adapters

The [Krea](https://huggingface.co/Alissonerdx/BFS-Best-Face-Swap/blob/main/docs/krea-2.md), [Klein](https://huggingface.co/Alissonerdx/BFS-Best-Face-Swap/blob/main/docs/flux-2-klein.md) and [Qwen](https://huggingface.co/Alissonerdx/BFS-Best-Face-Swap/blob/main/docs/qwen-image-2.1.md) studies are adaptations of the author's workflows. Review the [Qwen Image 2.1 licence](https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) before considering any use beyond a personal research comparison.

Use the first, generated TH-equivalent scenes from TB and a fictional adult portrait. The generation inputs are the TB scene, then the Alex reference. Each case saves the unmodified synthetic scene, the complete edit for drift checks, the local mask, the composite and the posting PNG. No raw inspiration photo reaches the identity editor. A fresh run on different reference frames cannot claim the same baseline.

| Study | Conditions and deviations |
|---|---|
| BK | Krea Turbo FP8 in place of INT8, 1088 × 1360. Compare General Edit as a separate recipe, BFS 1.1 at weight 1 or .75, cropped or whole portrait and optional visible detail cue. Eight Euler steps, simple schedule. |
| BF | Klein 9B distilled, 1088 × 1360, four LCM steps and Flux2Scheduler. Compare rank 64 and 128, detail wording and portrait area, the two Qwen3 8B text encoder quantisations and no adapter. Skip automatic background removal and automatic expression captions. |
| BQ | Qwen Image 2.1 with the eight-step accelerator in every case. Compare no head adapter, V1, V1.1, V1.1 alternative, detail words and full portrait. Keep the 4∶5 scene at 1024 × 1280 for native multiples of 32. Follow the generated reference latent size, then match the original frame for compositing. The local 0.43 KSampler offers `deis` and lacks `deis_2m`. We use `deis` with the simple schedule throughout this family. |

Each study has one seed per location. Visually check the entire frame as well as the head and mask. Review camera direction, expression, visible glasses, hair, lighting on the neck and hand, changes to other people, and seams at the mask. Only comparisons within a family can isolate individual changes. A full portrait affects context and pixel count together.

~~~sh
python3 scripts/alexlab/assets.py --models "$models" bfs_krea klein_te8 bfs64 bfs128
python3 scripts/alexlab/assets.py --models "$models" bfq_10 bfq_11 bfq_11alt q21 q21_te q21_vae q21_p
python3 scripts/alexlab/adapter_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch BK --suite krea --dry-run
python3 scripts/alexlab/adapter_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch BF --suite klein --dry-run
python3 scripts/alexlab/adapter_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch BQ --suite qwen --dry-run
~~~

### Is Z-Image a useful first pass?

The [RealBench V1 snapshot](https://imagebench.ai/realbench-v1/local--z-image-turbo-6b) lists a local Z-Image Turbo system in a five-model pool with human votes. The [methodology](https://imagebench.ai/blog/realbench-v1-methodology) combines subjects beyond portraits. The results motivate a comparison, without predicting its outcome on Alex. ZA and ZX use the exact same scene instructions as AW and AX and a fixed 1088 × 1360 canvas. The seed list is shared for repeatability. Different architectures do not map a particular noise seed to the same composition.

ZP follows the [official ControlNet example](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_z_image_turbo_fun_union_controlnet.json) with three adaptations. It takes the saved Depth Anything maps in place of Canny edges, uses the [2.1 Lite 2602 eight-step model patch](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1) and uses the same fixed 4∶5 canvas as ZA. The reference photograph never reaches the generator as an RGB photograph. The depth map contains relative structure, including outlines of bystanders. The full written description supplies the colours.

~~~sh
python3 scripts/alexlab/assets.py --models "$lab/scratch/models" z_turbo z_vae z_text z_control
python3 scripts/alexlab/z_first.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch ZA --action --only objects action --seeds 27012026 13042024 31102025 --dry-run
python3 scripts/alexlab/z_first.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch ZX --action --only visible_state viewpoint --seeds 27012026 13042024 31102025 --dry-run
python3 scripts/alexlab/z_first.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch ZP --dry-run
~~~

Include `model_patches: model_patches` in the path entry for the scratch models. All three groups use eight steps of res_multistep with simple, flow shift 3 and CFG 1. ZP compares text-only, depth weights 0.5 and 1, adding a more precise contact description at 1, adding lighting to the latter, and ending the original full-strength control at 0.55. This last number is a schedule fraction, with no assumption that it equals a fraction of the eight evaluations. Inspect posture, object contact, colour, background structure and unintended bystanders before deciding whether to test an Alex pass.

### Action in an ordinary picture

The action test AW pairs a description of objects with one describing the same person using them. Three places and three shared seeds give nine pairs. The two prompt versions in each pair use the same local Turbo model, plain Euler sampling and no edit or style adapters. The idea comes from a [five-frame comparison with rejected photos](https://note.com/veluna/n/n300fea72a4a9) and a [Krea example involving an incorrectly used object](https://note.com/redbickey/n/nb750eeebaac3). This uses original scenes and a different model configuration.

~~~sh
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$lab/.." --batch AW --suite action --scenes shop bakery kitchen --seeds 27012026 13042024 31102025 --width 1088 --cooldown 35 --limit 18 --dry-run
~~~

The criteria to check are the presence of the hand and key prop in the frame, visible contact, whether the action makes physical sense and whether the subject looks into the lens. Count a hidden grip as unclear. Check action-specific evidence separately. The pear should meet the bag opening, the stream should connect spout and mug, and the bakery door should be visibly ajar with a hand on its handle.

AX repeats the same nine situations with a visible relation and then adds a clause about viewpoint or relative position. See a [hand contact checklist](https://ai.aivip100.com/guide-ai-hand-object-contact-image.html). Keep the same criteria. At the bakery check from which side we see the doorway, and whether a foot is on each side of the threshold. In the shop look for fingers holding a single fruit partly hidden by the rim. In the kitchen check whether the water begins at the spout and reaches the inside of the mug.

~~~sh
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$lab/.." --batch AX --suite contact --scenes shop bakery kitchen --seeds 27012026 13042024 31102025 --width 1088 --cooldown 35 --dry-run
~~~

### Input colour and real camera check

The [source list](camera_controls.json) includes the creator credit, license, original link and Wikimedia checksum for each of 21 publicly licensed phone captures. These are comparison measurements only. The files are never sent to an image model. Run this with the ComfyUI Python environment, OpenCV, Pillow and its LittleCMS support. It reads public files totaling about 100 MB. Set `ui` to the ComfyUI source folder and `lab` to your trial output directory.

~~~sh
phones="$lab/library/comparisons"
python scripts/alexlab/phone_files.py "$phones"
python scripts/alexlab/phone_check.py "$lab" A J2 JA J5 --phones "$phones" --out "$lab/phone-study.csv"
python scripts/alexlab/loader_check.py --root "$ui" --phones "$phones" --out "$lab/icc.csv"
~~~

To run independently, omit all four batch names above. Each frame has a centre 4∶5 crop. Colour distributions use 640 × 800. The image-detail check uses 960 × 1200 with a Sobel gradient at the displayed scale and after smoothing with σ 1.25. It reports the 99th percentile strength and a median ratio restricted to intermediate gradients. The sides measure two exterior strips in the upper part of the frame. They may include the foreground. This exploratory measurement is sensitive to texture, image encoding, placement and contrast. More edge energy can reflect shadows, noise or sharper edges. There is no target score.

### Colour controls on saved files

The CG tests require [ChromaGrade at the tested commit](https://github.com/v3devv/ComfyUI-ChromaGrade/tree/9ef7f1cd747f542d4201297ef86d43e79493bad8), the project's optional-reference nodes and core ComfyUI 0.43. Run on a separate server with `--cpu` and an empty `CUDA_VISIBLE_DEVICES` so this pass uses no GPU. Put the plugin on that server's whitelist if needed. The input folder can be a private study folder with the same structure as ComfyUI. The script reuses the saved PNGs from A, JA and J5, checks their hashes and refuses to overwrite different inputs.

```sh
python3 scripts/alexlab/grades.py --root "$root" --lab "$lab" --base-url http://127.0.0.1:18321 --batch CG --dry-run
# Remove --dry-run to submit the jobs. The remaining commands verify their outputs.
python3 scripts/alexlab/take_colour.py "$lab" A CG --out "$lab/CG-colour.csv"
python3 scripts/alexlab/grade_checks.py "$lab" --out "$lab/CG-patches.csv"
```

Each grade starts from the same saved identity result. The control round trip should be pixel identical. Recheck the regions in grade_checks.py if the pose, seed, crop or input file changes. The black and white pixel measures in the two tables use different definitions. One is based on lightness in a 640-pixel analysis copy. The other detects any channel near its minimum or maximum at native resolution.

### Compare fine texture at posting size

Measure one crop of each picture in sRGB at 1080 × 1350 with Lanczos, keeping the same patches for the two local JPEG encodes. Inspect the CSV by exposure group and scene. Run again with a looser flatness cutoff to check for dependence on the patch selection. A blank sample with too few patches must remain missing.

~~~sh
python scripts/alexlab/residuals.py "$lab" TB TH VD AW --phones "$phones" --quality 90 82 --out "$lab/flat.csv"
python scripts/alexlab/residuals.py "$lab" TB VD AW --phones "$phones" --quality 90 82 --flat 1.5 --out "$lab/flat150.csv"
~~~

The script fits planes to block averages first. It checks all three channels, excludes clipped and very dark regions, and reports separate shadow, midtone and highlight bins. In each eligible 24 × 24 tile the y1, y2 and y4 columns measure RMS luma differences at spacings 1, 2 and 4 after removing constant slopes. The scale gives the standard deviation for independent noise on a flat patch. The c1 column uses both colour difference channels. The hh column measures the diagonal high frequency band. Use one median per photograph. The script deduplicates identical images within each batch and stage.

#### Second ISO sample

[Sixteen photos](check_iso.json) were selected on the basis of metadata before inspecting their pixel values. Use eight per group, at most ISO 50 or at least ISO 400, with a reported 23–29 mm equivalent focal length. Each comes from a different credit, separate from the initial 21. All have flash off. Scenes and hardware are not balanced. The expectation from the first analysis is higher median y1 at high ISO. Check the same sign after quality 90 and with a flatness cutoff of 1.5. Keep photos with fewer than ten tiles missing. Report coverage and the effect of dropping one file from each group.

~~~sh
python scripts/alexlab/phone_files.py "$phones" --check-iso
python scripts/alexlab/residuals.py "$lab" --phones "$phones" --check-iso --out "$lab/iso.csv"
python scripts/alexlab/residuals.py "$lab" --phones "$phones" --check-iso --flat 1.5 --out "$lab/iso150.csv"
~~~

#### Fine texture at delivery size

LU uses the three saved TH posting PNGs from `check`, one 1080 × 1350 photograph per location. Install the current [local preservation nodes](setup_lock.py) in the test instance and restart it. All grades are optional. The new texture node starts off. A trial at the intended display scale compares the clean copy, independent brightness variation, weak correlation across neighbours, a dim-area version at two strengths, and an intentionally stronger independent treatment. This takes inspiration from a [Japanese JPEG and noise experiment](https://note.com/g_f_guild/n/nfcc17684e934) but changes one channel family at a time and uses different input images.

~~~sh
python3 scripts/alexlab/texture_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch LU --dry-run
# Remove --dry-run to apply all eighteen treatments, then measure.
python scripts/alexlab/texture_check.py "$lab" --out "$lab/texture-LU.csv"
~~~

Source pixels, noise seed and flat tile locations are fixed within each scene. Compare untreated and treated images at delivery size before and after the same quality 90 and 82 encodes. The audit requires an exact clean copy and at most one level of rounding difference between the three channel increments before JPEG. Inspect plain walls, midtone skin, white clothes, thin hair, railing edges and distant people at 100%. A change in the flat-region measurement does not establish a perceptual gain.

The additional LW run tests rounding the increment to whole levels before the PNG saver truncates fractional values. The reference node is off by default. When turned on it uses rounded steps unless overridden. LU explicitly selects fractional increments.

~~~sh
python3 scripts/alexlab/texture_trial.py --root "$lab/local" --lab "$lab" --base-url "$url" --batch LW --whole-steps --dry-run
python scripts/alexlab/texture_check.py "$lab" --batch LW --out "$lab/texture-LW.csv"
~~~

### Flash and sampling

The [source workflow discussion](https://www.reddit.com/r/StableDiffusion/comments/1ukxk2t/krea2_realism_no_lora_images/) includes a failed reproduction with Euler ancestral and beta. [Night Flash](https://huggingface.co/SEEDRAAI/Krea-2-LoRA-NightFlash) recommends Euler ancestral and beta as well. Use plain Krea Turbo FP8 in both trials at the posting aspect ratio. The indoor version keeps the original eight steps for the trigger and adapter tests and uses a softer weight of 0.8. The author's taller aspect ratio and other model formats are outside this comparison.

~~~sh
python3 scripts/alexlab/assets.py --models "$root/models" night
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$lab/.." --batch NV --suite ancestral --scenes stairs --width 1088 --seeds 27012026 13042024 31102025 --cooldown 35 --dry-run
python3 scripts/alexlab/experiment.py --base-url "$url" --output "$lab/.." --batch AV --suite ancestral --scenes beach --width 1088 --seeds 27012026 13042024 31102025 --cooldown 35 --dry-run
~~~

Check clipped skin, any hard shadow relative to the background, hair edges, lettering, repeated objects, hand contact and wardrobe. NV includes a control with the trigger but no adapter. AV checks daylight with six settings and no LoRAs. They are text-only scenes before identity.

### Different decoders with one common sampled image

VD keeps Qwen Image as the input VAE. It takes the final latent from the 4-step (stairs) or 5-step (beach and plaza) reference stage followed by the remaining text-only steps. Each sampler output feeds five decodes in the same graph. This isolates reconstruction. An end-to-end substitution could also change the encoded reference.

~~~sh
python3 scripts/alexlab/assets.py --models "$root/models" krea_vae wan_vae real_vae hd_vae texture_vae
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch VD --base-url "$url" --cooldown 30 --seconds 4800 --suite decode --scenes beach stairs plaza --seeds 27012026 13042024 31102025 --width 1024 --dry-run
python3 scripts/alexlab/decoder_check.py "$lab" --phones "$phones" --out "$lab/decoder.csv"
~~~

Remove --dry-run to submit nine cases after staging the models and three scenes. The audit verifies the default branch against J2 and J3 and expects those files locally. The scene stage is Qwen. The other four outputs are wan, real, hd and fix (Texture Fix). With --controls-only, the audit uses only the phone files. They are read locally for image statistics. No external camera files are submitted to a model.

Each result has three views. The native output is 1024 × 1280 in this comparison. The Lanczos 1080 × 1350 copy is an enlargement for delivery. The JPEG view uses one local OpenCV quality-90 encode and decode, with no attempt to predict a specific platform's encoder. The tracked columns in the decoder audit use a common set of low-detail tiles per case and view. They project against the phase of a two-pixel pattern at its original resolution, following the pixel centres across resizing. Otherwise 512 original cycles across the frame would be measured at 540 cycles after enlargement. The unprefixed columns check the current pixel grid and choose flat patches independently. These diagnostics cannot determine whether a person sees an artifact.

### Outdoor shade at posting size

The six CPU runs below all use the same few images. Each treatment compares exposure, edge settings or both, and contributes no new seed. Use a private CPU ComfyUI session with an input directory shared with the lab. Its output parent is the directory above the lab. Copy the full as_inf_scene_lock package from this checkout and restart that session first. These tests use no detector weights and require the J2, JA, J5 and CG image files. Use the same Lanczos implementation for all posting copies.

~~~sh
alexlab_shadow_trial() {
    python3 scripts/alexlab/shadow_trials.py --lab "$lab" --root "$root" --base-url http://127.0.0.1:18321 "$@"
}
alexlab_shadow_trial --batch SL
alexlab_shadow_trial --batch SC --scenes plaza --input cg100
alexlab_shadow_trial --batch SR --edge-mode relative --edge 1.35
alexlab_shadow_trial --batch SX --edge-mode relative --edge 1.35 --scenes plaza --input cg100 --only edge guided_edge
alexlab_shadow_trial --batch SB --edge-mode shade --edge 1.5 --only neutral guided edge guided_edge
alexlab_shadow_trial --batch SQ --edge-mode shade --edge 1.5 --scenes plaza --input cg100 --only neutral guided edge guided_edge
python3 scripts/alexlab/check_shadows.py "$lab" --out "$lab/shadows.csv"
~~~

The recorded inspection regions in check_shadows.py are valid only on the exact named PNGs. For a fresh render on another machine, inspect the crop and supply new geometry and hashes if the images differ. The shadow exposure node defaults to off. A white mask selects where to apply the exposure. The existing edge control uses the opposite convention on its protect socket, where white areas stay untouched. Radius for exposure controls the guided map, while radius for the edge control determines the width of local softening.

For a separate GPU comparison, JS reuses the JN moment prompt and changes only the short phrase about midday light. The three seeds include both a previously problematic case and a prior control. This is exploratory.

~~~sh
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch JS --base-url "$url" --cooldown 30 --seconds 4800 --suite plaza_sun --scenes plaza --width 1024 --seeds 27012026 13042024 31102025 --dry-run
~~~

### Indoor exposure and an alternative editor

~~~sh
python3 scripts/alexlab/finish.py --output "$lab/.." --batch I --inputs "$lab/local/input" --scenes stairs --suite exposure --seeds 27012026 13042024 31102025 --require-study-inputs --seconds 3600 --cooldown 45 --dry-run
python3 scripts/alexlab/stair_light.py "$lab" K Z I --out stair-light.csv
python3 scripts/alexlab/assets.py --models "$lab/scratch/models" moss_sft moss_text moss_vae moss_edit
python3 scripts/alexlab/moss.py --lab "$lab" --batch MT --scenes kitchen --only plain --dry-run
python3 scripts/alexlab/moss.py --lab "$lab" --batch M --scenes beach stairs plaza --only finish community reversed --require-study-inputs --dry-run
~~~

The first four I variants cross flash and window clauses. Keep the two alternative prompts separate from that factorial comparison. The lighting diagnostic uses fixed elliptical samples of the first stair render and reports median CIELAB lightness and chroma coordinates. Check that the samples still fall on cheek, forehead, shoulder, hand and wall in every comparison. Hair, pose changes and an open hand can invalidate these measurements.

The MOSS run is independent of Klein. It uses ComfyUI 0.43 stock nodes and the same two PNG inputs. The edit request and the photograph order must agree. The default 896 × 1120 canvas is an exploratory test. The official and community schedules differ in several controls, including CFG and negative text. See [the edit template](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_moss_image_edit.json) and [the community workflow](https://github.com/PedroMarinhoDev/ComfyUI-Moss-Image-Edit-Native/blob/main/example_workflows/moss_image_edit_multi_reference.json). The testing server must know the model directories before running either path.

### Compare face lighting to everyday phone portraits

[The camera list](camera_people.json) credits 27 publicly licensed Wikimedia Commons photographs. The files are for measurement only. They are kept outside the generation inputs, editing, reference selection, likeness comparisons and training. Each record includes its source page, camera model, credit, licence, byte count and checksum. Use the script to fetch the originals or add `--verify-only` if they already exist.

~~~sh
python3 scripts/alexlab/phone_files.py "$lab/library/comparisons" --people
CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 python3 scripts/alexlab/person_light.py "$lab" phone --out "$lab/person-phone.csv"
~~~

This needs the same checked face parsers and detector as [the contrast test](face_contrast.py) and the [clothing parser](garment.py). Use a batch name in place of `phone` for generated pictures at least 1080 pixels wide. The comparison uses the central 4∶5 crop, tagged source to sRGB conversion, and the same area reduction to 1080 × 1350. It uses the first SDR frame. The camera classification comes from the lens model field in each JPEG.

I picked adult portrait and event file descriptions before viewing pictures, one credit each. The filters include phone generation X or newer, numeric software versions, 19–36 mm equivalent lens, ISO and flash records, at least 1640 pixels on the shorter side and a JPEG under 10.5 MB. Illustrations, historical reproductions, multiple lead subjects and obvious editing software were avoided using metadata. EXIF alone cannot establish that a photo was never edited. These sources favour posed portraits and their camera mode is unknown.

Report the number of comparable faces and their width distribution. At least 100 pixels in each dimension and both head parser checks are required. The background excludes a 14-pixel margin around the foreground classes found by the clothing parser. An area covering less than 8% of the frame is left unmeasured. Edge width uses the same side samples as [edge_width.py](edge_width.py), with at least 40 samples spanning four 32-pixel cells in each frame. A missing width can mean a plain wall, smooth blur or simply a close crop. Shadows, photographs of crowds and clothing behind the lead can also confuse the mask.

See [DXOMARK's front camera protocol](https://www.dxomark.com/dxomark-selfie-how-we-test-smartphone-front-camera-still-image-quality/) for the importance of subject distance. Their [consumer panel](https://www.dxomark.com/smartphone-portraits-skin-tone-rendering/) also separates preference from simply increasing brightness.

### Small changes to focus on finished images

These are separate tests. They do not update the One Take preset. BKN and BKW were run in a CPU-only ComfyUI 0.43 process using the same model paths for the depth weights and YuNet. Install the scene lock package, the detector and the local depth estimator. Keep this process on a different local port from the generation server. Use its base directory for `$focus` and set its output directory to the parent of `$lab`.

```bash
python scripts/alexlab/focus_planes.py "$lab" phone SF OT OS XA XB OX OP OC OU --out "$lab/planes-1.csv"
python scripts/alexlab/focus_trial.py --root "$focus" --lab "$lab" --batch BKN --suite near --dry-run
python scripts/alexlab/focus_trial.py --root "$focus" --lab "$lab" --batch BKW --suite wide --dry-run
# Remove --dry-run to save 18 post files in each batch, then measure.
python scripts/alexlab/focus_pairs.py "$lab" BKN BKW --out "$lab/focus-pairs-1.csv"
```

The graphs take six verified local synthetic frames at a time. Off, light and more use effective pupil scales of 0, 1.25, 2.4 mm for the closer takes and 0, 2.4, 4 mm for the wider ones. The added far-field disk diameter in pixels is approximately the apparent face width times that scale divided by an assumed 150 mm face width. For an ideal thin lens, the projected width of a target is magnification times its real width. The circle diameter at infinity is the same magnification times the entrance pupil diameter. See the [camera geometry in this bokeh benchmark](https://www.dxomark.cn/wp-content/uploads/2018/02/image-quality-benchmark.pdf). A cropped detector box and a relative depth prediction are rough guides. The camera may already have produced some of this blur.

The maximum additional spread per axis is capped at 1.65 pixels at 1080 across. Eleven off outputs match their existing posting PNGs exactly. The SF example only has a native take, so that one is scaled and quantized once for all comparisons. Inspect `BKN-morning.jpg`, `BKN-turn.jpg`, `BKW-market.jpg` and `BKW-street.jpg`. Use the source PNG at 100% as a second check. Only `focus_planes.py` reads the licensed real-phone control set for aggregate measurements. No phone control was used in a generation or finish graph.

For the detailed comparison, rerun `focus_trial.py` with `--suite near --batch BKD --detail light` or `--suite near --batch BKF --detail more`. Run `focus_pairs.py "$lab" BKD BKF --original BKN --out "$lab/focus-pairs-2.csv"` after both finish. These use common rounding to the nearest byte for all three variants. The reference added to the four-way analysis is the unmodified BKN take.

### Selfie framing in one location

SF adapts [the Photoshoot wording study](https://github.com/phareworks/ComfyUI-Photoshoot/blob/main/docs/GUIDE.md) to a dressed adult at a bakery, three seeds and a 4∶5 frame. It keeps framing first, followed by the camera, person and room, without a style adapter. The original used other seeds, prompts, dimensions and a different scene. Inspect each frame for a separate visible phone, a foreground arm that actually exits the frame, a low view showing the underside of the chin, the observer's view of the ceiling and a shoulder in front of the turned head. A centred face alone cannot decide perspective. The text-only images test camera control before any identity edit.

~~~sh
python3 scripts/alexlab/experiment.py --output "$lab/.." --batch SF --base-url "$url" --limit 18 --seconds 4800 --cooldown 35 --suite selfie --scenes bakery --seeds 27012026 13042024 31102025 --width 1088 --dry-run
~~~

### Verify the checkpoint comparison

The [CSV audit](check_formats.py) reads three files from [Merserk's Krea 2 Turbo dataset](https://huggingface.co/datasets/Merserk/Krea-2-Turbo-Checkpoint-Format-Benchmark/tree/bfc7935ca4e35f2bf278e286a882f1c1aa038edc/metrics). Data by Merserk, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The audit verifies the pinned files, joins their published measurements and computes new paired direction counts, differences and subgroup medians. Download the original image_core.csv, image_advanced.csv and trajectory.csv into one folder, keeping the raw file bytes. No benchmark pictures or scripts are needed.

~~~sh
python3 scripts/alexlab/check_formats.py "$metrics" --out "$lab/formats-audit.csv"
~~~

## Research register

For public discussions of scene control, camera and pose, run `python3 scripts/alexlab/scene_sources.py "$lab/library"`. Its search stage saves a sample plan separately from the first two catalogues. The global request limit applies even when the last entries in that sample have no discussions yet.

The second topic `--topic exposure` samples reports on lighting, face harmonisation, phone snapshots and flash. One author's posts on several sites do not supply independent evidence. The index distinguishes downloaded texts, extracts of pages opened in the browser, and unverified search leads.

[Sources and test implications](sources.json) separate claims by authors, users, benchmarks and actual workflows. literature.py makes bounded, paced public requests and caches them under a local library path. It stops on rate limiting. Browser extracts and public source files were collected separately. The complete local register distinguishes links, search snippets, opened extracts and retrieved text. Its URL counts are not counts of independent validations.

The second search pass uses `python3 scripts/alexlab/related.py "$lab/library"` for more camera styles and identity methods. The searches can surface mirrors of the same model. Keep the primary card and treat reposts as pointers. The source index collapses exact duplicates, but manual review is still necessary when multiple sources describe a single experiment.

```sh
python3 scripts/alexlab/literature.py "$lab/library" first
python3 scripts/alexlab/literature.py "$lab/library" catalog
python3 scripts/alexlab/literature.py "$lab/library" cards --limit 120
```

index.py checks every cited URL against the local cache. On a partial cache pass --notes followed by a local JSON file containing just the relevant annotations or an empty array. Do not publish the raw cache or personal media.

## Combined identity test on a saved first take

* [Klein with optional Z-Image](combined-finish.json) combines the identity pass, an optional same-size texture pass, the scene-preserving composite and both saves. It starts with Z-Image and the edge adjustment off. Model pickers on inactive branches still need valid choices for ComfyUI's queue validation.
* [Klein only](combined-light.json) omits all Z-Image references. Use this file when only the Klein, Qwen 8B, FLUX.2 VAE and the small scene-preservation models are installed.

These are separate lab files for ComfyUI 0.43. Follow the optional node setup below and supply a 4∶5 **generated** scene plus a square Alex portrait. For the preset portrait crop, use the 1024 px neutral portrait in `assets/persona_refs`. Put a copy in ComfyUI's input folder. The first file selector expects your own generated frame. A different face image may need different crop coordinates.

1. Inspect the first take before editing. The full environment and clothing outside the edit area will be retained. Use the existing first-pass workflow to create another composition if needed.
2. Leave the identity instruction brief. For a known outfit or accessory, add a short description of the visible item and the pose. Avoid specifying an additional light source by default.
3. Keep the seed fixed and start with **Add Z-Image texture** disabled. Check the white edit area and compare the unprotected edit below. If you have the full workflow and all models, switch the texture option on and look for changes in facial features, hair, lighting and eyewear. Only the selected edit feeds the scene composite.
4. The native file retains the first render's dimensions. A separate 1080 × 1350 copy uses Lanczos. The edge study affects only the posting copy. Try **isolated** for steep edges, with **off** as a control.

The internal conversion to 8-bit values is deliberate. It follows the same truncation used by saving a ComfyUI PNG before loading it for the next stage. The generated filename prefix is `AlexLabFinish`. To regenerate the templates from a saved 0.43 node schema, run

```sh
python scripts/alexlab/combined_ui.py --schema scripts/alexlab/combined_nodes.json --out "$lab/workflows/combined-finish.json"
python scripts/alexlab/combined_ui.py --schema scripts/alexlab/combined_nodes.json --without-z --out "$lab/workflows/combined-light.json"
```

## Compare the same two posts by facial region

[Feature study](feature_trial.py) borrows a question from a [ComfyUI practitioner](https://www.reddit.com/r/comfyui/comments/1m782hb/your_favorite_postgeneration_steps_for_realistic/). Could we keep the earlier features when a new render changes the face? That suggestion uses another diffusion pass and restores features. Here we first test the restoration alone. These are diagnostic composites of two **generated** 1080 × 1350 posts of the same fictional person. Each source pair was already on disk. No real photo enters this node.

Use the isolated CPU install with `as_inf_skin_response`, `as_inf_scene_lock`, the face detector and the checked ResNet18 parser in `models/alexlab`. Each batch checks both controls and two regions in both directions. Run HEA and HEB on the three Light cases in WL, HEC and HED on the older .33 finishes in WL, then HEF and HEG on the earlier scenes in WTO. The check needs the original saved outputs, code and input files and a new CSV name. It also needs the same six private synthetic reserve portraits and second parser as the contrast check.

~~~sh
python3 scripts/alexlab/feature_trial.py --root "$cpu" --lab "$lab" --batch HEA --dry-run
python3 scripts/alexlab/check_feature.py --root "$cpu" --lab "$lab" --reserve "$reserve" HEA HEB --out "$lab/region-first.csv"
~~~

Remove `--dry-run` to submit to the CPU instance on port 18323. Complete both batches before checking a pair. The check verifies the saved weights, exact complementary RGB sums and pixels outside each region. It reports fixed and newly detected landmark comparisons, the number of pixels touched and potential seam changes. A disagreement between the two alignment methods is worth inspecting. Record visible differences independently.

## Keep the first render after adding Alex

The [scene preservation workflow](keep-scene.json) compares two saved versions of **one generated take**. The first input is the new Krea render before the identity step. The second is a matching full-frame edit, e.g. the native Klein or Z-Image output. The original photograph from which Krea took inspiration belongs further upstream. Feeding it in place of the first render will reintroduce the source people and can misalign the mask.

The included [optional node](../../custom_nodes/as_inf_scene_lock) needs NumPy and OpenCV with DNN and YuNet in the ComfyUI interpreter. We tested OpenCV 5.0.0 on Linux. No OpenCV packages or files in the user's regular ComfyUI were changed during these trials. From this checkout use the interpreter that runs the target ComfyUI.

```sh
python scripts/alexlab/setup_lock.py /path/to/ComfyUI
python scripts/alexlab/setup_lock.py /path/to/ComfyUI --verify-only
```

Restart that ComfyUI and import the workflow. The installer will only add missing files and verify existing ones. It fetches a [small YuNet detector](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet) and [MediaPipe segmentation weights](https://huggingface.co/senty-au/selfie_multiclass_256x256-ONNX) under `models/alexlab`. The two models total about 16 MiB. At run time, automatic mask detection reads the local files, with no recognition model or embeddings. A manual mask skips both models.

* **White marks the area of change.** Inspect the mask. Only one prominent woman should be included. If automatic detection misses a strand or picks the wrong subject, connect the first input's MASK output to `manual_mask` and draw on the first input. Include both hairstyles. A manual mask must be at the scene dimensions. A black or all-white mask is rejected.
* **context_colour** adjusts the edit using the colour difference in the surrounding region and a few lightness bands. Try 0 and 1 before selecting intermediate values. The mask and context remain independent. Check the join at the hair, shoulder and neck. Local colour cannot repair clipped highlights or invent a missing cast shadow.
* **edge_px** is the outer width of a short mask transition in pixels at the initial frame size. It does not change the diffusion grid or run a blur over the full scene. The native output keeps unmasked pixels exactly. The separate posting copy resamples the complete frame to 1080 × 1350.

The generic UI expects the two uploads. An example with known inputs and a verified replay of the original set can be built with the following commands. Replace SCENE with beach, plaza or stairs. Supply the scene as `alexlab_scene_SCENE_27012026.png`, its Klein pass as `alexlab_K_SCENE_27012026.png` and the two Z variants as `alexlab_z15_SCENE_27012026.png` and `alexlab_z33_SCENE_27012026.png` under the test server's input folder.

```sh
lab="$HOME/Pictures/AlexLab-2026-12-14"
python scripts/alexlab/lock_ui.py --schema scripts/alexlab/lock_nodes.json --scene plaza --variant z33_match --out "$lab/workflows/lock-plaza-z33.json"
python scripts/alexlab/finish.py --output "$lab/.." --inputs "$lab/local/input" --batch S2 --suite keep_scene --require-study-inputs --dry-run
python scripts/alexlab/check_lock.py "$lab" S2 --inputs "$lab/local/input" --out "$lab/S2-check.csv"
python scripts/alexlab/plaza_light.py "$lab" --out "$lab/plaza-light.csv"
```

Remove `--dry-run` to submit the test cases before running the pixel check. The plaza light script is for the inspected scene in batches A, K and Z only. The six other portraits used by `measure.py` are optional for diagnostics and never enter the scene preservation workflow.

## Check flash wording, colour and hard edges

Batch I tests the last lighting sentence in the stair prompt with fixed generated scenes. Batch IC crosses an [LCS adapter](https://huggingface.co/lrzjason/Consistance_Edit_Lora) with that last sentence on three scenes. The [release announcement](https://www.reddit.com/r/StableDiffusion/comments/1sojzpl/flux2_klein_9b_lcs_consistency_lora_20260415/) specifies Base. IC checks compatibility with our existing distilled checkpoint. Install the optional adapter with `python3 scripts/alexlab/assets.py --models /path/to/ComfyUI/models lcs`.

Batch SE needs the additional S2 `z33_match` outputs, copied as `alexlab_S2_SCENE_27012026.png` under the test server's input folder. It compares two resizing routes, a global adjustment and three local adjustments on the 1080 × 1350 grid. The optional edge node defaults to off. The effect mask shows filter weight, including areas where actual 8-bit pixels can be unchanged. The pixel audit reads the images themselves.

```sh
python scripts/alexlab/finish.py --output "$lab/.." --inputs "$lab/local/input" --batch I --suite exposure --scenes stairs --seeds 27012026 13042024 31102025 --seconds 3600 --cooldown 35 --require-study-inputs --dry-run
python scripts/alexlab/finish.py --output "$lab/.." --inputs "$lab/local/input" --batch IC --suite consistency --seconds 3600 --cooldown 35 --require-study-inputs --dry-run
python scripts/alexlab/finish.py --output "$lab/.." --inputs "$lab/local/input" --batch SE --suite edge_controls --seconds 360 --require-study-inputs --dry-run
python scripts/alexlab/stair_light.py "$lab" I --out "$lab/stairs.csv"
python scripts/alexlab/edge_check.py "$lab" --out "$lab/edge-review.csv"
```

Inspect the dry runs before submitting them. The diagnostics expect the matching completed batches and the archived A calibration frames. Review the regions visually first. A relocated face or sleeve can invalidate a measurement.

## Check repeated details

These are local inspection aids. The tests use OpenCV and NumPy. Both diagnostics analyze 640-pixel-wide copies in memory. They preserve the original files. The gallery flags candidates when settings are visible. Blind review hides the flags.

```sh
python3 scripts/alexlab/repeats.py "$lab" R D P --out "$lab/repeats.csv" --stages scene
python3 scripts/alexlab/scene_match.py "$lab" A D R P --out "$lab/matches.csv" --stages scene source
python3 scripts/alexlab/gallery.py "$lab" R P L E Z K A D
```

* The first command compares 48-pixel tiles of high-pass detail to non-neighboring areas on the same row, within 24 pixels vertically. It counts tiles that move together to within three pixels. A gallery cue requires five such matches, vertical movement at most five pixels and one match of at least 0.85. A second cue allows more vertical movement if at least eight matching tiles span more than 180 pixels vertically with a peak of at least 0.90. This rule was added after the J beside example repeated a full person with a six-pixel vertical offset. The thresholds are exploratory. Changes in scale or orientation can hide repetitions. Check railings, fences, hair, palms and shadows visually.
* **Between a photo and its source**. The second command compares textured tiles on both sides to batch A's source render in a vertical range of ±64 pixels. The source cluster describes tiles with similar translations and a normalized correlation of at least 0.70. Direct matches move at most four pixels on each axis. A high count can indicate the original objects are still there. This check is deliberately insensitive to the middle of the picture. No person is identified.
* The metrics use [OpenCV template matching](https://github.com/opencv/opencv/blob/5.x/doc/tutorials/imgproc/histograms/template_matching/template_matching.markdown). Synthetic texture tests cover exact copies, shifted copies, blank inputs and repeated subregions. A pattern match by itself says nothing about aesthetic quality.
