# AlexLab · what has actually held up

These were exploratory tests on a fictional adult persona. Three original scenes supplied the first comparison. The camera trials also use a kitchen and a bus stop. The working goal is a plausible ordinary snapshot at 1080 × 1350 with consistent identity. Keeping the face, taking scene inspiration, reproducing a chosen pose, preserving apparel, maintaining the original light and avoiding defects are distinct criteria.

## Practical starting point

For the current four-output experiment, start with the [short results guide](RESULTS.md) and [Alex Shade](README.md#open-alex-shade). The early three-output version below remains available for comparison.

**Keep the output before Z as the likeness baseline.** The current working compromise is **Light**, a separate five-step Z finish at .15. The reviewer accepted this provisionally after comparing the three newer faces side by side. With the input portrait visible the reviewer recognised Alex before Z, while the older .33 Z finish made the face look more photographic and more like somebody else. Several of those finished images had been preferred when the question was whether the scene looked photographic. The two questions need separate reviews. See the [likeness check](#where-did-the-likeness-go) below.

Start with [Alex Light](alex-light.json) and its [setup instructions](README.md#open-alex-light). One run saves the scene and both face versions. Four of eight steps use the aligned reference by default. In the three earlier shots the reviewer kept coming back to, we used four on the staircase and five on the plaza and beach. Those examples used written scene descriptions, followed by an identity edit and the older .33 Z finish. Background people can still resemble those in the original, especially on the beach. The older [New Take](new-take.json) graph is useful for switching the entire identity edit off.

### The two controls worth testing first

The [Alex Shade workflow](README.md#open-alex-shade) is a separate experiment that saves the earlier outputs. For a requested change such as removing glasses, try **manual** with **Keep General Edit after photo release** switched on. For a variation with minimal direction, start with **new take** and leave it off. If the scene already has uneven light and the face looks evenly filled in, compare **Light** with **Shade**. The private **Alex Shade** chapter shows these in actual browser runs.

The two plaza replays both asked to remove the sunglasses and kept the outfit explicit. In the first render, the default left the sunglasses in place. The automatic face instructions then described them as a feature to preserve. Enabling only switch 751 removed them in the first render. The later instructions dropped the sunglasses and they stayed off. The two embedded graphs differ only at that switch. Both lighting adjustments skipped because the head moved. The [controlled trials](late_paths.py) test three seeds in the same scene. Neither the browser pair nor those trials prove this will work for all edits.

### Where to see the whole workflow change

The private **Then and now** comparison pairs the earlier 017 settings with saved ComfyUI exports from [Take Two](README.md#open-alex-take-two). The first row in each location uses the same scene seed, 27012026. Compare eyewear and head angle on the plaza, the background group on the beach, and the step edges on the stairs. The earlier beach request specified red. The later requests were empty. The input resampling, guidance, model stack and instructions differ between the workflows. The last two columns, on the other hand, show the same portrait before and after the Z finish.

The [source check](briefing.py) requires six recorded browser runs. For each one it verifies the saved-file checksums, dimensions and embedded request, seed, schedule and denoise. It also checks that the marked and unmarked crops are identical in RGB. Changing the first take can alter the automatic text for Alex. No browser example adds another entry to the render count.

### Where do the local changes stop?

The [Take Two workflow](README.md#open-alex-take-two) lets you paint over a visitor or screenshot control in the reference. Krea sees the full image for the first three steps. Two versions run through step five, one with the photo and one without. Only the marked cells use the shorter version at the join. The last three steps can redraw the entire scene. Compare this with the earlier [visitor test](#do-the-changes-stay-near-the-selected-visitors).

I opened the staircase in ComfyUI's Mask Editor and marked the upstairs visitor and right arrow. This selected 499 of 20,480 cells. Three browser runs used the same reference RGB, crop, seeds and automatic instructions. One ignored the marks. One used them. The third used the original PNG with the earlier release enabled and nothing selected. I compared the two changes separately with the ignored version. Both sets of text matched across all three runs after the eyewear fix below.

The table gives the percentage of pixels where any stored RGB channel changed by more than 32 of 255 levels. The rim is the four-cell band around the selection, up to 32 native pixels in either axis. These are [pixel measurements](check_take_regions.py). The cutoff is a diagnostic choice.

| Comparison | Marked area | Rim | Farther away |
|---|---:|---:|---:|
| Early release, first scene | 53.64% | 15.98% | 1.22% |
| No selection, first scene | 0.72% | 0.05% | 0.02% |
| Early release, Light | 53.84% | 15.99% | 1.35% |
| No selection, Light | 0.70% | 0.06% | 0.02% |

The visitor and the little square at the right edge disappeared. The bright window and stair rail also changed. The rail still looks bent. A second run of this one photo and seed is evidence of repeatability on this example. We cannot infer a general success rate. There is no guarantee that unpainted areas will stay identical.

An earlier comparison showed why the printed prompts matter. The caption described the outfit and expression, then added “no sunglasses visible.” The eyewear check independently returned NONE. Our text filter treated these compatible observations as conflicting and discarded the entire outfit description. We replayed four exact saved first renders through the caption and prompt nodes. The revised node recovered the missing notes twice. It kept the other staircase description and the positive plaza sunglasses description unchanged. A new render with the same seed sometimes produced a different caption, so it would have missed this bug. Check the [eyewear trial](#can-two-extra-words-bring-back-the-glasses) for the visual consequences of a missing cue.

### How well did Take Two work in a clean checkout?

Ten new submissions on ComfyUI 0.43 passed the [browser and file checks](check_take_two.py). All 30 output files had the expected dimensions. In the nine runs with sliders, every one of the 36 slider layers matched the corresponding output or comparison image. A separate local [contact sheet](take_proof.py) archives the actual cropped inputs and saved outputs before ComfyUI clears its temporary files. Setup instructions and the workflow are in this repository. Private inputs stay local.

The three reference pairs used seed 27012026. The baseline uses the reference for five of eight steps. The brush stops using it two steps earlier in the marked regions. Compare the **first** scenes to study that change. Even though the text for Krea matched within each pair, the automatic details used later by Klein varied on the beach and plaza. Both text fields in the interface were blank.

| Scene | Marked | Seconds, baseline → brush | Visible result |
|---|---:|---:|---|
| Stairs | 2.4% | 110 → 153 | Lost the visitor and screenshot control. Bent rail remains. |
| Beach | 9.5% | 119 → 154 | Different groups on both sides. A low dark head by the counter is hard to interpret. |
| Plaza | 3.5% | 120 → 163 | Larger group near the middle of the bridge. The raised hand is lower in both takes. |

These are individual local 3090 Ti runs including captioning, identity and Light. The protective cooling pauses, load order and reuse of model data varied. All four beach and plaza edits retained the dark glasses. The beach expression became more neutral. The brush changes what the model draws and cannot guarantee novel people or accurate hands.

The remaining cases test a photo with no painted area, two versions of a bookshop request and the blank bakery example. **The automatic eyewear check added clear eyeglasses twice to bare eyes**, on the bookshop and bakery. The bookshop version with automatic details disabled had identical first-scene pixels and kept the eyes bare after editing. This comparison removes all the automatic notes. It does not isolate a single word.

### What made the bookshop grow glasses?

The original question said “What covers the foreground woman's eyes?” It suggested sunglasses first. I tried another version with bare eyes first, asking about a frame over the nose and beside the temple. I crossed each wording with the whole first take and a 448-pixel head view. The same text encoder read the same generated people. TQ2 reused the ten browser takes above, including the two failures. The two bookshop versions share identical scene pixels. That leaves nine distinct scenes. The old question on the full frame got seven right. The other three combinations got nine right. None of the nine had real clear glasses in the scene.

EY tests [three settings](lenses.py) at two seeds with and without a request for clear glasses or dark sunglasses. I labelled shuffled head views by visible eyewear before reading any predictions. All 18 results were readable. The full-frame versions of the two bus shots already cut into the sunglasses. One of the 18 repeats the original bookshop failure pixel for pixel. Treat that one as a development example. Model and image count alone overstate the variety here.

| Question and view | Bare | Clear | Dark | Correct on the 17 other pictures |
|---|---:|---:|---:|---:|
| Old, full scene | 4/6 | 6/6 | 6/6 | 16/17 |
| Old, cropped head | 6/6 | 6/6 | 6/6 | 17/17 |
| Frame check, full scene | 6/6 | 6/6 | 6/6 | 17/17 |
| Frame check, cropped head | 6/6 | 6/6 | 6/6 | 17/17 |

Both errors were false clear lenses in a bookshop. A rule requiring agreement from the crop before saying clear also passed, with an extra model call. **Take Two now asks the frame question on the whole first take.** Only that text changed. It costs the same number of calls. Changing the option order and the visual instruction together leaves their individual effects open. [Research on misleading visual questions](https://aclanthology.org/2026.acl-long.1941.pdf) tests erroneous suggested counts. It motivates checking the question itself, without establishing the cause here. The original [13-scene trial](#can-a-separate-visual-question-recover-the-detail) had passed too. None of the four readings guarantees that the later editor will keep the right glasses.

### Did the reading actually change the final eyes?

Yes, in two direct replays. The bakery and bookshop first renders each matched their old scenes pixel for pixel. Restoring the old question reproduced the earlier scene, Alex and Light outputs exactly. Asking the new question removed just the erroneous instruction to keep clear glasses. The pair on her face disappeared from **both** final versions at both locations. Her gaze at the bakery still turns farther left than in the first render.

Two further controls tested intentional eyewear. A new bookshop request for clear glasses kept them through both edits. The plaza retained the dark lenses. The shape and precise position still drift. Across the six fresh browser submissions, 18 saved images passed their size checks and all 24 layers in the sliders matched the corresponding files. The [proof export](take_proof.py) checks for identical source pixels and a single changed sentence before writing the paired page. These tests are small and deliberately include two previously failing cases.

### Can the results be restored in the browser?

Six complete submissions in an isolated 0.43 checkout covered the blank default, a photo with both fields empty, the same photo with the smile cue, two written reference examples and a text-only bookshop scene in the plain graph. The smile test reused the exact cached first scene. All 20 comparison inputs in the five slider runs matched the corresponding output or comparison image pixel for pixel. At 1080 × 1350 the three Light recreations differed from WL by a mean absolute 0.61, 2.44 and 0.99 levels per channel out of 255 for sunset, leaves and sofa respectively. The original and rerun captions matched. The first render already differed by 0.49, 2.24 and 0.81. Do not mix earlier files and rerenders for fine-grained comparisons.

The browser check also exposed two failure cases. Opening a saved workflow could recentre an off-centre crop, especially if a second preview URL arrived. The revised widget kept the sofa crop when the cache key changed and reset the box when a different photo was selected. In a separate seventh submission the instruction to include a friend in the bookshop led to two prominent people. The identity stage stopped after saving the scene. Removing that sentence gave one clear foreground person and both Alex outputs. A single example cannot establish the failure rate.

The [Alex One Take](alex-one-take.json) [install and replay](README.md#open-alex-one-take) is a working technical experiment. On the new plaza seed the reviewer rejected both the depth-only scene and the same scene with Alex, despite their close pose scores. Even the version without depth was unconvincing. We stopped using depth guidance for the next reference trials. A misplaced hand, a hard shadow and an implausible expression each matter more than a smaller average landmark error.

For a first render you already like, use the separate approach below.

1. Inspect the first render before adding identity. Reject seams, stray phones, duplicated people and broken clothes here. A finish pass can preserve all of them.
2. Start from a saved 4∶5 render and a head-and-hair crop of the neutral Alex portrait. Try the [two-input editor](klein-finish.json). The exact replay instructions add a scene-specific description. The general workflow has a shorter editable instruction.
3. For sunglasses, describe the frames and head direction. Leave out eye colour for covered eyes. For bare eyes, omit eyewear words. In one of the staircase edits, even a conditional mention of glasses added a clear pair.
4. For likeness, **keep the Klein edit without Z** as a separate output. The .33 finish changes the mouth, eyes and skin on these new scenes. Some of the earlier texture comparisons still favoured that version. See [the stage check](#where-did-the-likeness-go).
5. The native Klein render is 1088 × 1360. The posting file is a small downsample. This branch is for evaluating experiments. The 017 workflow stays separate.

## Where did the likeness go?

The reviewer judged **none of the three new scenes** to look like Alex, even after improvements to the expression and lighting. That changes how we choose a baseline. Previously we had kept a five-step Z-Image Turbo pass at 0.33 because the resulting photos were often preferred. That preference did not establish the face was still Alex.

The [stage check](stage_faces.py) follows WJ and WP through the entire process. Each comparison starts with one newly generated Krea frame. Klein edits it using a 640-pixel front crop of Alex. It goes through two branches. One puts Klein's edited head back into the new picture immediately. The other first runs Z-Image Turbo at the same 1088 × 1360 with the instruction `realism`, DPM++ 2M SDE, beta, five steps, CFG 1, denoise .33. The branches use the same head compositor, local colour settings and final size.

Three WP controls replayed WJ exactly. Removing those leaves **27 different Klein frames on just 12 Krea takes from three source photographs**. Each score is the median SFace cosine against six other synthetic Alex pictures kept out of model training and reference inputs. This table gives the median of those case scores. Each row gives equal weight to all 27 edits. Many share their first frame.

| What the check sees | Find the face each time | Keep the Klein landmarks fixed |
|---|---:|---:|
| Before Alex, generated scene | .121 | .135 |
| Klein directly | .532 | .532 |
| Z directly after Klein | .375 | .365 |
| Posted with Klein alone | .533 | .537 |
| Posted with Klein plus Z | .358 | .356 |

* **Every paired comparison fell after adding Z.** Median paired drop at posting size was .144 with fresh alignment and .149 when the five landmarks stayed fixed. The same direction held when comparing with the actual conditioning portrait. Those numbers have no percentage interpretation. They cannot establish that the middle photo looks like Alex.
* The difference is already present in the two raw decodes. It also survives the same posting transform on each branch. The texture pass is enough to account for a substantial change in this measurement. Fixed landmarks on the initial Krea picture can be misleading if the head has moved.
* The earlier JA, J5 and TH comparisons offer another check. Their input Klein pixels match exactly within each pair. The reserve score fell on 13 of 14 posts. The exception was TH at the bakery (.251 to .268). The neutral front score fell in all 14. Even our more popular pictures had drift.
* For scale, the six supplied portraits score .60–.74 against the reserve. Similarities among the six reserve pictures themselves have a median of .70. They are close headshots with different resolution and illumination from the posts. This comparison has no calibrated pass line. The selected character itself varies between angles.
* We repeated the fixed-landmark measurement on temporary 112 px analysis inputs. Both candidates and all six comparison portraits received the same transform. The score still fell in 25/27 edits with colour removed, 26/27 with grayscale contrast equalised, 27/27 with the outer face attenuated and 25/27 with fine detail also suppressed in grayscale. In the last condition the median paired change was −.087 instead of −.149. Downsampling the original six portraits before alignment barely moved their median (.694–.701 for simulated box widths 48 to 192). None of these controls simulates an actual distant snapshot or identifies a unique cause.

The local [likeness review](likeness.py) shows four selectable source portraits, matching crops of the generated photos and an option to see both full frames. The first six pairs are the three newer faces and three earlier scenes. Neither is a valid choice. [Two human experiments](https://journals.sagepub.com/doi/10.1177/17470218211009771) found multiple photos can help recognition, while also making people more likely to accept a match. The viewer records which portraits were inspected. Those experiments did not test synthetic identities. Our informal feedback came from one person who had seen labelled comparisons.

A [Klein workflow creator](https://www.reddit.com/r/comfyui/comments/1v0ci54/character_creation_deep_dive_w_krea2_zimage_turbo/) recommends .2–.3 for skin and fabric. A [Qwen 2.1 practitioner](https://note.com/roomliveman_k/n/n4c5c3380d9fa) reported cheek spots and a shifting face at .38, choosing nine steps at .25. Both reports suggested testing the amount of re-rendering. [A separate Klein discussion](https://www.reddit.com/r/comfyui/comments/1r27m1y/face_fix_post_klein9b/) recommended a portrait plus a close crop. The [follow-ups](finish_identity.py) separate these interventions. In the two-portrait test the repeated front portrait controls for adding both a reference and plural wording.

### Can one Krea render avoid the extra editor?

WA held the original scene through the first four or five of eight steps, then used either the written instructions alone, Alex in the vision encoder with the identity adapter, or Alex plus the scene in that encoder. All 18 results had one main subject. Adding Alex changed the hair and face but the new identity still varied. Changing whether the scene was also visible helped at the plaza with four opening steps (.190 to .283 reserve cosine) and hurt with five (.263 to .195). At the beach the difference was under .011 in either direction. On the stairs the eyes and face retained a similarly pale, rounded appearance in both treatments. These are exploratory checks at one seed. The text controls also differed from J2 by 1.02–4.90 levels per channel on average, so they cannot serve as pixel-identical historical replays. Use the controls from the same run.

### Change only the portraits

WI uses one fixed generated frame per scene, the WP wording (one for red leaves and sunset, two for the sofa), the same Klein seed 27012026, and no Z. The front controls exactly replayed all three prior scenes, raw edits and posts. Each column gives median cosine similarity to six withheld Alex portraits at posting size. These are three examples at one seed. The two-portrait conditions change the wording from one numbered input to two. Use the duplicate column as the control for this.

| Scene | Front | Side | Smiling front | Front twice | Front plus tighter crop | Front plus side |
|---|---:|---:|---:|---:|---:|---:|
| Red leaves | .512 | .507 | .482 | .512 | .481 | .551 |
| Sunset | .466 | .574 | .483 | .542 | .511 | .590 |
| Sofa | .533 | .531 | .542 | .565 | .560 | .576 |

Two angles exceeded the repeated front in all three. Yet in the sunset photo the woman almost stopped smiling. The smiling front portrait kept the teeth visible in that frame. On the sofa she kept her eyes closed with all six inputs. Her head turned farther to the side with a single side portrait. These results suggest testing the expression and head direction as well as which person is depicted. The route with the closest score can lose the moment.

### Did the second angle help again?

WN repeats WI at Klein seed 13042024. Everything else stays the same, including the three Krea pictures and their seed. Both batches reproduce the earlier WP neutral controls at the first scene, the raw identity edit and the posted size. All posts here precede Z.

| Scene | Front | Side | Smiling front | Front twice | Front plus tighter crop | Front plus side |
|---|---:|---:|---:|---:|---:|---:|
| Red leaves | .414 | .450 | .377 | .403 | .412 | .477 |
| Sunset | .532 | .590 | .528 | .564 | .537 | .571 |
| Sofa | .607 | .545 | .564 | .576 | .591 | .597 |

Across both batches, compare **front plus side** with **front twice**. The second input is a three-quarter view pointing left for leaves and sunset, right for sofa. The [pair check](angle_check.py) verifies the same text, seed, first image, input count and second crop size. It allows a different horizontal centre for the new head and ignores output filenames.

* With a fresh face alignment per photo, the median, mean and nearest scores were higher in all six posted pairs. Among the 36 individual reference comparisons, 32 increased. The change in the paired median ranged from +.007 to +.073. Each trial used the same six withheld Alex portraits.
* Holding the landmarks of the duplicate fixed gave five higher medians and one small decrease (−.003 on the second sofa). Using the landmarks of the two-angle edit gave six increases. Before compositing, the raw edits gave six higher medians with all three alignments.
* Grouped by withheld views, all six pairs improved on the two profiles and the two three-quarter views when averaged within each group. Four improved on the two frontal smiles. Against the simpler **one front** approach the second angle helped five of six. The single front reference at .607 on the second sofa exceeded the combination at .597.
* The sunset mouth-smile estimate changed from .080 to .025 and from .305 to .154. The smiling front alone retained visible teeth at both seeds. Her eyes stayed closed on the sofa. This comparison uses only three poses and says nothing about a new setting. The two-angle control is worth a separate test for likeness. A neutral portrait can also be the wrong cue for a smile.

### Reintroduce the old Alex adapter at the end

WLH changes the Klein identity stage only. Each of the same three new scenes has the neutral front portrait and the WP text, with or without the prefix `vexa_person, ` and model weights 0, .35 and .70. WTH replays the resulting PNGs through Light. The 54 matching stages (scene, raw identity and posting copy without Z) were pixel-identical and all three bypass cases exactly reproduced the WL Light posting copy. Here are the fixed-landmark similarities to the six reserved faces after Light.

| Scene | No adapter | Word only | .35 | .35 and word | .70 | .70 and word |
|---|---:|---:|---:|---:|---:|---:|
| Red leaves | .401 | .413 | .401 | .459 | .463 | .507 |
| Sunset | .445 | .476 | .377 | .503 | .419 | .443 |
| Sofa | .434 | .459 | .450 | .488 | .517 | .480 |

Two cautions matter. The word alone changed the image even without the adapter. And the highest setting helped more on one scene while hurting another. At .35 with the word, the reserve score increased on all three versus the word alone, including with fresh landmark detection. The smile on the sunset image and the angle on the sofa also changed. The single seed and score do not establish which photo a viewer would prefer.

### Retest the adapter on the earlier scenes

The improvement from .35 and the word did **not** carry over to the original three photographs. WLO used the same six settings as WLH. All nine control frames (first take, identity and posting version) matched their older JA or J5 equivalents exactly. WTO used each of those generated identities to make Light. The 54 inputs and no-Z posting controls matched WLO pixel for pixel.

| Light finish | Portrait | Word only | 0.35 | 0.35 and word | 0.70 | 0.70 and word |
|---|---:|---:|---:|---:|---:|---:|
| Stairs | .544 | .504 | .570 | .520 | .566 | .558 |
| Plaza | .413 | .381 | .347 | .354 | .354 | .376 |
| Beach | .318 | .319 | .326 | .335 | .323 | .326 |

These are fixed-landmark reserve cosines after posting. At the beach the small gain in column four reverses when finding landmarks again (.326 to .286). At the plaza, the .35 and word condition scored lower with both methods. On the stairs the lips separate with the word alone. Compare the controls before ascribing that change to the adapter. Keep the LoRA optional.

On the newer and older scenes together, all 36 edits scored lower after Light than their own version without Z. This holds under both alignments. Median paired changes with fixed alignment were −.097 in WTH and −.071 in WTO. These are **six variants on each of six scenes**, all at one identity seed. A decrease in this diagnostic can accompany a photo the reviewer prefers.

### Did the way we chose the reference create that result?

[Expression-Diverse References](https://arxiv.org/abs/2610.11023) reports a problem with measuring identity against one neutral image. Even real subjects can score lower when their expression changes. Their method also compares against the closest of several different expressions. Our six withheld Alex images mix pose and expression. These are four turned views and two frontal smiles. We can't separate pose from expression in these reference portraits.

The [repeat calculation](reserve_check.py) starts with the same 36 pairs as above. Each image contains one prominent generated subject. **Fixed** uses the five Klein landmarks for both outputs. **Free** finds new landmarks on each. All earlier medians were reproduced within .000011. Each number counts decreases from the portrait before Z to Light.

| How we combine the references | Fixed | Free |
|---|---:|---:|
| Median over six | 36 / 36 | 36 / 36 |
| Mean over six | 36 / 36 | 36 / 36 |
| Closest of six for each image | 34 / 36 | 34 / 36 |
| Use the portrait's closest match for both | 34 / 36 | 34 / 36 |
| Every one of the six declined | 24 / 36 | 24 / 36 |
| Compare the six separately | 198 / 216 | 193 / 216 |
| Omit each reference once and take the median | 213 / 216 | 206 / 216 |

With the closest of six the median change was −.057 fixed and −.050 free. Two **plaza** cases improved with both alignments. Both had the adapter's trigger word and used the .35 or .70 identity weight. The closest reference changed during the redraw in 16 of 36 fixed comparisons and 20 of 36 free. Taking the maximum can mask some of the change.

To check for expression drift, we reused the [motion readings](motion.py) only after confirming that all 36 outputs without Z exactly matched the earlier portrait pixels. In 14 pairs from five scenes the change in each of four signals (smile, jaw opening, blinking and squint) was no larger than the larger within-image range across crops. In **all 14**, the nearest and median scores still fell under both alignments. The other pairs include a beach case with a .25 change in the smile estimate. This retrospective screen cannot establish that the expressions stayed identical. The signals themselves are sensitive to image quality.

The extra tests reuse one set of renders. They show that a few particular reference portraits or the median alone are unlikely to explain the whole pattern. They give no new human votes. Keep the unredrawn portrait available.

### Is it the VAE or the redraw?

WL starts with those same three Klein edits saved as PNGs. The codec row goes through the Z autoencoder with no diffusion. All other rows use Z-Image Turbo BF16, prompt `realism`, DPM++ 2M SDE, CFG 1, beta, shift 3 and seed 27012026. Compare the posted results made from the same head selection and palette correction. Below are the fixed-landmark changes in reserve cosine from no Z.

| Pass | First sigma | Red leaves | Sunset | Sofa |
|---|---:|---:|---:|---:|
| Codec alone | — | +.009 | −.002 | −.003 |
| Five steps at .15 | .205 | −.139 | −.044 | −.097 |
| Five steps at .20 | .298 | −.228 | −.053 | −.125 |
| Five steps at .25 | .392 | −.265 | −.066 | −.152 |
| Nine steps at .25 | .392 | −.256 | −.082 | −.159 |
| Five steps at .33 | .534 | −.287 | −.072 | −.153 |

The codec alone had a small effect here. All 15 redraws lowered the score with either fixed or fresh landmarks. The weakest redraw had a smaller loss than the old setting on each frame. Nine steps instead of five at .25 did not consistently help. This says nothing by itself about whether people prefer a resulting photograph.

The denoise slider selects a **tail of a discrete schedule**. For 5 at .33, this ComfyUI version constructs a 15-step beta schedule and keeps the last five steps plus zero. The first noise weight is .53351. At .15 it builds 33 steps, starting at .20466. The [scheduler](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/samplers.py#L1433-L1442) and [flow mixture](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/model_sampling.py) were checked by running the local KSampler code. These numbers do not specify a visual percentage retained.

Replay caveat. The 3 scenes, 3 Klein inputs and 3 no-Z posts matched WP pixel for pixel. The .33 replay from a file instead of the in-graph tensor had small differences from WP. Mean absolute differences in the three 8-bit posts were .035 to .056 levels per channel. All comparisons above are internal to WL.

### Is an empty texture prompt better?

A [Qwen user](https://www.reddit.com/r/comfyui/comments/1qktz3i/why_cant_i_get_better_results_from_qwen_image/) suggested a low-strength Z finish with an empty prompt. [WZP](z_words.py) tests that advice on the same three Klein portraits. At each strength the only change was removing the word `realism`. The 36 replay controls shared with WL matched pixel for pixel, including post size and the raw texture result.

Among nine same-strength comparisons, the median absolute change in the held-out portrait score was .0025 with fixed landmarks and .0042 after detecting landmarks again. Removing the word improved four fixed comparisons and five redetected comparisons. At .15, the fixed changes were +.0015 on red leaves, −.0044 at sunset and −.0013 on the sofa. There is no consistent direction.

The amount of redraw mattered more. Going from .15 to .10 improved five of six fixed scores and all six redetected scores, by a median .0385 and .0192 respectively. The exception was sunset with the word, down .0003. Even at .10 all six fixed scores remained below the unprocessed edit. Three underlying pictures cannot tell us whether the weaker treatment retains the photographic effect the reviewer liked.

### Which part of the face moved the score?

A [ComfyUI discussion](https://www.reddit.com/r/comfyui/comments/1m782hb/your_favorite_postgeneration_steps_for_realistic/) suggests restoring the earlier eyes, lips and brows after changing the skin. I tested a narrower question using pairs of **finished posts**. Which differences between the Alex and Z versions mattered to the likeness check? For each pair I retained the earlier eyes and their immediate surroundings, the mouth, the central features together, or areas both parses labelled skin away from these features. I also made the inverse of each region, for instance changing the eyes alone. These tests use no extra diffusion.

The [verification](check_feature.py) checked all 108 files against nine input pairs, including repeated controls. All 36 complementary pairs added up to their two inputs at every pixel. The median change relative to the earlier Alex post is shown below. The face is aligned to the **posted** Alex landmarks throughout. That differs from fixing the landmarks on the raw Klein output before compositing.

| What the Z finish changed | Light, six scenes | Older .33, three of those scenes |
|---|---:|---:|
| Full finish | −.058 | −.143 |
| Eye area only | −.006 | −.056 |
| Everything except the eye area | −.063 | −.090 |
| Everything except eyes, nose and mouth | −.043 | −.069 |
| Mouth only | −.006 | −.001 |
| Skin away from features only | −.016 | −.042 |

On the leaves image, changing only **3,709 eye-area pixels** after Light moved the score by −.114, compared with −.134 for the whole change. Keeping the eyes, nose and mouth from before Z limited the drop to .007. On the sofa with closed eyes, the eye-only change was just −.009 against −.089 overall. The sunglasses and stairs broke the pattern. Keeping the old eye area in the beach and stairs photos worsened the fixed-landmark measurement. Keeping all central features helped four of six by that measure, but the result on the plaza switched direction when the landmarks were found again.

The [masks](../../custom_nodes/as_inf_skin_response/feature_study.py) use the union of landmark regions in the two pictures. Eye regions can include glasses, brows and small areas of hair. The cosine comparison is nonlinear. The numbers are not additive contributions. These combinations can also create a fresh seam or double edge, especially around the lip line or a pair of glasses. They identify areas to inspect. They do not establish that a composite looks better. I kept this operation out of the default workflow.

### The face could look more real with less fine contrast

The Z pass could improve the impression of a photograph in side-by-side review. A natural guess was that it added pores. The measurements went the other way.

[Two segmentation models](face_contrast.py) measured a decrease in the fine-contrast statistic in 24 and 22 of the 27 edits at 0.33. Their masks can move as features change. The [paired check](finish_detail.py) instead uses one fixed patch on the native 1088 × 1360 grid. Both parsers have to label each location skin in both images. A six-pixel margin removes locations near other features. The margin increases to twelve pixels for a second check.

| Test | Common skin only | With the larger margin | Median movement of five landmarks |
|---|---:|---:|---:|
| Before and after 0.33, 27 edits | Down in 22, median −5.1% | Down in 24, median −6.3% | 3.9 px |
| Before and after Light, 18 adapter variants | Down in 16, median −4.9% | Down in 15, median −4.7% | 2.9 px |

These are paired relative changes in a compressed measure of variation in log lightness adapted from [Cho et al.](https://arxiv.org/html/2610.26517v1). Each row uses just three scene photographs. Differences between rows also reflect the different inputs. In a separate three-image control, the codec alone reduced this measure by a median 1.2% and the landmarks moved 0.4 pixels. A detector can move when contrast changes. The distances are approximate.

With the small margin the median correlation between the finest variations before and after the strong pass was .17. For the smooth light and shade it was .96. At Light on the 18 adapter examples those values were .51 and .995. The fine detail was being changed substantially even as its contrast fell. A shift in position alone can also reduce the correlation.

The [Camera Raw team](https://blog.adobe.com/en/publish/2019/05/14/from-the-acr-team-introducing-the-texture-control-uk) shows examples of reducing the contrast of medium features while leaving small details visible. [Face perception experiments](https://pubmed.ncbi.nlm.nih.gov/22055429/) also distinguish the roles of shape and texture in recognising a face and judging age. Neither establishes that artificially reducing contrast makes Alex look more real. A useful next comparison is to leave her features alone and change contrast very lightly on the skin.

### What if Z can change only small skin details?

The [surface test](contrast_trial.py) transfers only parts of the change in luminance between Klein and Z at the exact same coordinates. [WaveFace](https://openaccess.thecvf.com/content/CVPR2024/papers/Miao_WaveFace_Authentic_Face_Restoration_with_Efficient_Frequency_Recovery_CVPR_2024_paper.pdf) trains different paths for broad structure and small details. [Facial texture transfer](https://arxiv.org/abs/1706.04306) warns that mismatches between the inputs can create artifacts. These informed a simpler diagnostic. Neither published method was run in AlexLab.

1. Use the same Klein head twice, before and after the Z redraw. Select common skin away from the contour, feature boundaries, sharp edges and exposure extremes. Work on luma, leaving all three channel differences unchanged. Compare less and more local contrast, fine detail under 2 px, medium detail between 2 and 5 px and the two together. The scales are Gaussian standard deviations. Each change is bounded to ten levels before mixing.
2. **Hold the outline fixed.** In HK a difference of up to four levels on the cheeks changed the automatic head mask. Pixels beyond the skin moved by up to 132 levels in the 1024 × 1280 composite. HKA reused the exact changed-skin pixels, detected the binary head outline on the unchanged identity, and applied the normal margin once. The exterior change vanished across all 15 active comparisons. A difference at the hairline in the first test is not evidence that the texture itself looked better.
3. **Protect closed eyes.** An alternative parser flagged 173 changed eye pixels over the 15 active HKA edits, all in the sofa shot. Its labels are estimates. In HKB, HTB, HZB and HCB the two eye positions and the direction between them define exclusion regions even if the primary parser sees ordinary skin.

The [pixel checks](check_contrast.py) cover 60 active changes plus 12 bypasses. HKB used Light as donor, HZB used the old .33 Z, HTB used the .35 Alex LoRA with its word and Light, and HCB used Light on the earlier stairs, plaza and beach. They share six first photos. No eye, lip or hair pixels flagged by the second parser changed on the native adjusted layer. No pixels beyond the adjusted area changed after compositing or posting, allowing for the area and Lanczos sampling footprints. The median absolute change in reserve cosine was .00464, with signed changes from −.02184 to +.01948. These comparisons do not give the new approach a win. The changes are often hard to see even in a crop. They do not imitate the change in mouth shape or illumination that may have made a full Z pass appealing.

## Does a softer room make the dog look real?

The reviewer noticed a plastic-looking dog in the generated sofa scene. All four WJ takes already show it before Alex. In a rectangle across the dog and cushion (columns 815 to 1023, rows 640 to 972), **every RGB value stayed the same through the final portrait edit**. Changing the face adapter cannot repair that area.

A separate focus test softened fine detail in the room. It left the dog's eyes and unusually even fur much as they were. A [phone owner and their dog](https://www.reddit.com/r/GooglePixel/comments/18yngp5/) reported a similarly distracting difference in apparent sharpness even on a real device. [Other dog owners disagreed about the softness](https://www.reddit.com/r/pixel_phones/comments/1jkgu60/google_9_pro_smooths_out_photos_too_much/) visible in a second example. These are informal reports. They do not prove the same problem in the generated pictures.

WD rerendered the first stage 18 times. Same photo, three seeds. Each seed used three descriptions with and without a short instruction to keep detail behind the woman soft and low contrast. It did **not** use a depth model or a feathered reference.

* With a short mention of the white dog and dark green cushion, there was a dog in six of six pictures.
* With that sentence omitted, the dog became a pale blanket in **all six**. Only the text changed. Four steps of aligned guidance kept the rough position and colour of the object even when the object itself changed.
* Explicit detail about tufts of hair, darker strands and worn fabric produced six dogs, but light marks appeared on the green cushion in all six. This test bundles several words. It cannot attribute the marks to just one.

For the short description, the median fine-detail residual on the right fell from 2.43 to 1.87 with the softer-room instruction. All three seeds went down, as did the three pairs with the more detailed description. The reference itself measured 1.49. This is the mean absolute high-pass residual on an 8-bit grey crop at width 676. The region also includes the cushion. It changes with exposure, motion, compression, pose and fabric. One generated image reached 1.48 while retaining the toy-like eyes. A match here is insufficient.

When a detail needs to survive, name it once in the scene description. Check the first take before spending time on the face. The extra room instruction also moved the subject and introduced objects beside the sofa in one seed. It remains optional.

### What if only the dog and cushion change?

I compared 18 RealVisXL proposals and 18 Z-Image proposals using three generated versions of this room. The two models saw the whole native frame. The final change was limited to the right-hand corner. The [pixel check](check_room.py) confirmed that no RGB value outside the mask support changed in any of the 36 native results. The mask has a soft edge. The image itself gets no blur filter.

| At the 676 px reference width, dog and cushion patch | Median high-frequency residual | Median edge width |
|---|---:|---:|
| Inspiration, single sample | 1.49 | 4.61 px |
| Original generated room | 2.10 | 3.60 px |
| RealVisXL at .30 | 1.77 | 3.79 px |
| RealVisXL at .40 | 1.86 | 3.96 px |
| Z at .25 | 2.44 | 3.62 px |
| Z at .33 | 2.74 | 3.64 px |

Each method's row is the median across the three room versions, using the short description. Values cover a region, so changes in shape and texture can move the numbers. The [RealVisXL](https://huggingface.co/SG161222/RealVisXL_V5.0) pass smooths fur but makes dark eyes even less distinct in the first version. Z separates tufts at the expense of changing the eyes, chest and hairline. On these three variants the two models moved surface contrast in opposite directions. The original photograph already differs in pose and detail, so matching these numbers would be a poor reason to prefer one. Neither repair runs by default.

## Can an expression or lighting instruction rescue an edit?

[WP](finish_words.py) reused the three WJ frames shown to the reviewer. Its first seed replicated all three controls pixel for pixel at all six recorded stages. The other seed changes Klein noise alone. Z always gets the first seed. This tests repeatability of a face edit on **the same generated take**.

* Under the hat, naming the gentle smile brings back some of it in both Klein outputs. Describing rising cheeks and lip corners alone produced nearly neutral mouths. Smile estimates on the new Krea frame were .437. Before Z they were .003 and .001 on the original descriptions, .167 and .328 with the short addition and below .001 with the longer one. The smile is still weak. The eyes and chin differ from the portrait.
* In the red leaves, removing just the instruction about red light on the hair reduced the strongly red hair cast on both seeds. The striking **cheek** result was seed-specific. Median skin a* on the post fell from 24.5 to 17.2 on seed 27012026. On 13042024 it went from 18.3 to 18.5. A second version also omitted the warm flash sentence. This didn't fix identity.
* On the sofa, a general instruction about room light changed skin L* by at most one unit on either seed. Mentioning hair across a cheek and shadow on the eyelids reduced it by 2.2 and 2.7 units. This also moved highlights and made a new nose shadow. Hair and eyelid instructions were changed together.

### Is a short expression instruction too strong?

The [Klein smile discussion](https://www.reddit.com/r/StableDiffusion/comments/1ujceh3/ok_klein_give_them_the_faintest_most_subtle/) includes a useful disagreement over a small smile versus a smirk. A [Japanese example](https://note.com/mantajpars/n/n6719c8c35aca) describes the eyes and cheeks in addition to the lips. Our sunset example needs a little of the teeth to show. The eyelids and gaze need to stay the same too.

WQE and WQS each replay the six plain controls in WQ. All 12 replays matched at every saved stage, including the 1080 × 1350 post. Each scene uses only one frozen Krea render. The two seeds affect the Klein edit. The neutral Alex portrait and .15 finish stay fixed. Compare [the exact instructions](finish_cues.py).

| What the check measures | First render | Light | Add feature | Add feature and relative lighting |
|---|---:|---:|---:|---:|
| Sunset lip gap as a fraction of mouth width | .129 | .011, .021 | .219, .224 | .208, .241 |
| Sunset face minus shoulder lightness, L* | −14.1 | −1.6, −1.4 | −0.3, −1.7 | −3.6, −3.1 |
| Turn under the black cap in degrees, estimated | −14.4 | −25.0, −28.1 | −27.0, −27.8 | −26.1, −25.0 |
| Closed eyelids on the sofa, estimated blink | .634 | .498, .645 | .644, .667 | .655, .733 |

Naming a thin strip of teeth brings them back in both edits, but most of the opening is white and the mouth opens much farther. When only lighting is mentioned, the mouth stays closed. Comparing the eyes and cheeks with the brighter shoulder restores some shade under the brim. The gap is still about ten lightness points too small. Under the cap the direction was already correct. Naming the direction fails to correct the excess turn. On the sofa the eyes already look shut in both controls.

These are approximate landmark measurements on changed faces. They help locate a visible change, and do not measure photographic quality. The [PixelSmile study](https://arxiv.org/abs/2603.25728) trained Qwen adapters to control intensity and found weaker results with interpolation alone. [Adaptive-Origin Guidance](https://arxiv.org/abs/2602.03826) learns an instruction for zero change. Our two branches both perform the Alex edit, so the mixture experiment has a different starting point.

### Can two predictions produce an in-between smile?

I kept one sunset frame, the neutral Alex portrait and the Light finish fixed. During all four Klein steps [dual guidance](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy_extras/nodes_custom_sampler.py#L849-L902) combines the prediction for a gentle smile with the prediction for the same instruction plus “A narrow strip of her upper teeth shows between her parted lips.” I tried five weights on that addition, then four alternative wordings on their own. Each row uses a different seed for the Alex edit. These are eighteen edits of **one** scene.

| Lip gap as a percentage of mouth width | First render | Gentle | 25% | 50% | 75% | 100% |
|---|---:|---:|---:|---:|---:|---:|
| 27012026 | 12.9 | 1.1 | 1.0 | 17.7 | 23.0 | 21.9 |
| 13042024 | 12.9 | 1.8 | 3.3 | 19.6 | 20.9 | 22.4 |

Both edits jumped past the original opening between a quarter and half. The eyes and chin changed too. At 75% the opening was larger than at 100% on one seed. The three intermediate weights took about 60–66 seconds each here, against 44–45 seconds at 100%. The result at 100% matched the earlier single instruction at every saved stage. At zero the two outputs differed from the earlier gentle smile by a mean of .084 and .061 levels per posted colour channel on the 0–255 scale. Some individual pixels differed by much more.

“Her lips part a little in the middle” still produced two closed-looking mouths. “A sliver of white shows at the centre of her almost closed lips” produced a solid white strip on one seed. Median estimated lightness across the three brightest samples in each column of the inner mouth jumped from about 63 at the full narrow-strip instruction to 94 with that wording. The other seed had no comparable spike. See [the complete instructions and settings](expression_mix.py). I left these controls out of Alex Light.

### A better way of finding small changes in a smile

The sunset example has visible teeth. Its jaw coefficient was only .0016. The distance between the inner lips was about 13% of mouth width. A lip opening is different from exposing teeth, and exposed teeth are different from a smile. [Mileva and Burton](https://eprints.whiterose.ac.uk/id/eprint/132466/1/Smiles_in_face_matching_Mileva_Burton_2018.pdf) found that open smiles helped people compare unfamiliar faces. Their experiment did not test synthetic faces.

I reviewed 192 distinct generated face crops in hash order, hiding the measurements. The labels were my own visual judgements. Of 204 different frames, 12 had insufficient detections. I developed thresholds on 97 and used 95 from six different batches for the check. Several prompts, subjects and scenes recur across batches. There are only 11 clear positive examples in the check set. Three more were ambiguous. The table excludes those three.

| Cue in the check set | Detected of 11 clearly showing teeth | Incorrect flags among 81 with none visible |
|---|---:|---:|
| Jaw coefficient ≥ .02 | 4 | 0 |
| Jaw coefficient ≥ .005 | 8 | 4 |
| Smile coefficient ≥ .55 | 10 | 18 |
| Lip gap / mouth width ≥ .08 | 11 | 0 |
| Gap plus an interior region brighter and less red than the lips | 10 | 0 |

The gap alone flagged five of twelve ambiguous cases on the development set. The combined rule missed a smiling subject in warm side light in the check set. A talking mouth or a dark space between the lips could break the gap rule. This is a reason to run more difficult controls before letting the workflow write an automatic instruction. [Code and thresholds](lip_rules.py) include a check against accidental relabelling of a different image set.

### Can Alex look at the camera without turning her head?

On two generated profiles, a plain request for eye contact turned her head to face us. The [Eyes Direction adapter](https://huggingface.co/eric-venti-seeds/Eyes_Direction_Lora_Flux2Klein9B) could redirect the eyes while leaving the pose close. On the street crossing she already seemed to be looking towards the camera. The edit had little visible benefit there.

GZ used the [author’s sample workflow](https://huggingface.co/eric-venti-seeds/Eyes_Direction_Lora_Flux2Klein9B/blob/main/workflow/Eyes_direction_flux_2_klein_9b.json) with four Klein steps, seed 162 and fixed 1024-pixel squares. We measured head turn from the median of several landmark fits per image. Angles below are estimates in degrees. The last column counts pixels in the final 1080 × 1350 picture with a change over 32 in any channel after transferring just the eyes at full weight.

| Scene | Before | Plain request | Centre at .5 | Centre at 1 | Pixels over 32 |
|---|---:|---:|---:|---:|---:|
| Bakery | −43.9 | −8.3 | −43.3 | −41.8 | 24 |
| Bookshop | 41.7 | 12.0 | 41.2 | 41.1 | 257 |
| Crossing | 35.2 | 12.9 | 35.5 | 35.1 | 74 |

The direct request changes the instruction, adapter and second input together. For a second control we kept the trigger and guide but removed the adapter. That made literal red marks on the eyes in all three pictures. The guide and the adapter work together here. Moving the guide to either side at full strength moved the larger visible iris on both profiles in the expected direction between the endpoints. On the crossing, the difference was tiny. The two eyes do not necessarily track the guide equally.

GB sent the results through [the existing eye mask](gaze_post.py) in a second, CPU-only job. All three direct edits exceeded the geometry limit, so the node left the original pictures unchanged. All twelve adapter edits passed. The other three controls put an unedited square through the same resize. None of those changed any pixel by more than 32. The [audit](check_gaze_post.py) compared all 18 original files with the final RGB values outside the saved masks and found zero changed pixels there. An unchanged exterior still leaves room for unnatural eyelids or reflections inside.

One target and one seed per position cannot establish how often this works. The [landmarks do not estimate gaze](https://chuoling.github.io/mediapipe/solutions/iris.html), and the partially hidden bakery eye yielded an iris coordinate outside its estimated corners. [Head direction also changes what viewers perceive](https://pmc.ncbi.nlm.nih.gov/articles/PMC6124122/). Use the bookshop and bakery at their final sizes to judge the result. A face looking away can be just right for a candid shot. The experiment is optional and separate from Take Two.

## Can a local light adjustment keep the rest of the picture?

[FH, FR and FW](face_light_trial.py) used 18 pairs. One input is a generated Krea scene and the other is its finished Alex edit. The original photograph stays out of this comparison. [The experimental control](../../custom_nodes/as_inf_scene_lock/face_light.py) compares overlapping skin after aligning five points on the lead face. Even mode uses a single robust adjustment. Directional mode fits a limited slope in addition. Exposure and chroma are independent. Off is the safe default.

The [audit](check_face_light.py) checked all 72 recorded runs, including FX's six repeats with separate brightness, tint and full strength. All 18 off results match the original at native and posting size. Three pairs failed the head position or direction check, in the plaza, the red leaves and the bakery. Those passes were unchanged. The table covers the other 15 pairs at .6 exposure and .6 tint.

| Median absolute gap to the generated scene | Before | Even | Directional |
|---|---:|---:|---:|
| Skin L* | 2.48 | 1.46 | 1.14 |
| Skin a* | 1.36 | .89 | .94 |
| Skin b* | 1.88 | .88 | .89 |
| Left and right lightness difference | 2.34 | 2.24 | 1.49 |
| Top and bottom lightness difference | 2.58 | 2.57 | .81 |
| Skin lightness spread from percentile 10 to 90 | 2.04 | 2.01 | 1.71 |

The directional change improved vertical contrast in 13 of 15, with two misses. On the first sunset frame L* went from 40.1 to 34.6 toward a guide of 29.8. The full adjustment got to 30.9 but left a suspect boundary near the mouth. The largest adjacent-pixel step in the applied luma adjustment reached 9.2 code values at full strength.

Every native pixel outside the saved support remained the same. A separate SegFormer parser disagreed with the editing parser on some boundaries. It marked 22 changed pixels as eyes, 100 as lips, 145 as glasses and 543 as hair across the 15 directional edits. Its training labels overlap those used by the editing parser. Neither is ground truth. Matching this measurement cannot redraw an occlusion, a hat shadow or an expression. See also the [skin transfer evaluation](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/ipr2.70374) on disagreements between metrics and preference.

### Where did the shade under the brim go?

[WQ](finish_cues.py) replays exactly the same three first renders with two identity seeds, each with a control and two changes to the identity prompt. All 18 original stages on the six plain controls (scene, identity, no-Z post) matched WP pixel for pixel. With the new .15 Z finish, the first seed differed from WL by .016–.034 levels at posting size, averaged across pixels and channels out of 255. Reusing the in-memory identity frame instead of loading the saved PNG changes the inputs to Z slightly. Keep the controls within each batch.

The [shade check](check_shade.py) measures median skin L* minus a small fixed patch on the body. The starting frames and patches were inspected by hand. Both face parsers share training data. They are two ways to locate skin, without independent ground truth. These are rendered brightness differences. Makeup, albedo, facial geometry and exposure all matter.

| Sunset, seed 27012026 | First scene | Klein | Z .15 | Posted with Klein only | Posted with Light |
|---|---:|---:|---:|---:|---:|
| Face minus shoulder L*, SegFormer | −14.1 | −2.7 | −3.4 | −1.4 | −1.6 |
| Face minus shoulder L*, ResNet | −14.1 | −2.6 | −3.4 | −1.4 | −1.6 |

Most of that loss is already present after Klein. Both the face and the shoulder move in brightness before recomposition. At posting size, naming the shade under the hat changed the two control gaps from −1.6 and −1.4 to −3.6 and −3.9, averaged across parsers. Asking to preserve lighting in general reached −2.1 and −1.3. In the sofa example the first render also had a left-right skin difference of 16.6 points. Naming the light on the hands moved the controls from 5.0 and 9.6 to 3.3 and 8.7. Prompting can change exposure but did not reliably restore the pattern.

### Does a darker Alex input keep the face in the same shade?

In the [18 portrait exposure tests](portrait_exposure.py) I changed only the light level of the 640-pixel square identity input to Klein. The scene, text, portrait crop and Light settings stayed fixed. Half and quarter here mean multiplying linear RGB by .50 and .25, then converting back to sRGB inside ComfyUI. All six normal controls exactly reproduced WQ at each saved stage. The first scenes are identical for the two identity seeds in each location.

The [lightness check](check_shade.py) measures face minus shoulder at sunset, face minus arm in the flash scene and face minus hand on the sofa. Numbers are L* points averaged over two ways of finding skin. A negative value means a darker face. The first column measures the original Krea frame. The others measure saved Light posts.

| Scene and identity seed | Scene | Original input | Half light | Quarter light |
|---|---:|---:|---:|---:|
| Sunset 27012026 | −14.11 | −1.56 | −2.15 | −2.71 |
| Sunset 13042024 | −14.11 | −1.44 | −1.98 | −2.58 |
| Flash 27012026 | +0.50 | +1.21 | +0.93 | +0.83 |
| Flash 13042024 | +0.50 | +0.94 | +0.72 | +0.78 |
| Sofa 27012026 | −17.43 | −14.01 | −14.20 | −14.52 |
| Sofa 13042024 | −17.43 | −18.15 | −18.11 | −18.15 |

At sunset the quarter setting restored about **one eleventh** of the lost difference on both seeds. The shoulder itself barely moved in brightness. Even before Z, the quarter-light version still put the face only 2.4 and 2.9 points below the shoulder. In the second sofa trial the two skin estimates disagree on the direction of a very small change.

The similarity measure with fresh landmarks fell on five of six posts when the portrait had a quarter of its original light. With fixed landmarks it fell on two of six. Neither supports a general likeness improvement. This is a small comparison without a separate colour conversion control. It does not explain the training data or internal cause of bright faces. Keep the original Alex input. For stronger shadow recovery compare Light and Shade on the same saved scene.

### Can a broad correction recover the missing shade?

The [PixlStash node](https://github.com/Pikselkroken/ComfyUI-PixlStash/blob/main/nodes/local_lightness_match.py) smooths a difference in lightness and applies it to the edited image. Our [experiment](../../custom_nodes/as_inf_skin_response/local_shade.py) uses a tenth of the detected face width, caps the adjustment and limits it to a soft area around the face. The three versions estimate differences at the same pixels, after five-point registration, or just on overlapping skin after registration. In the last version, local estimates with few samples shrink toward the median. No reference photograph is used in this step.

LS, LSA and LSF give 54 CPU runs on the same six generated pairs. All six bypasses match WQ at native and posting size. The six overlapping-skin repeats at .60 matched in both sizes and masks. At native size every pixel outside the saved support remained fixed. An alternative face parser provided these L* measurements on the fixed region.

| Lightness of the face | First render | Alex Light | .60, same pixels | .60, shared skin | Full, shared skin |
|---|---:|---:|---:|---:|---:|
| Sunset, 27012026 | 29.8 | 42.3 | 36.3 | 35.2 | 30.5 |
| Sunset, 13042024 | 29.8 | 42.5 | 36.6 | 35.3 | 30.1 |
| Flash, 27012026 | 64.8 | 65.5 | 65.2 | 64.0 | 63.3 |
| Flash, 13042024 | 64.8 | 65.3 | 64.7 | 64.5 | 63.7 |
| Sofa, 27012026 | 55.2 | 58.2 | 55.4 | 55.0 | 52.8 |
| Sofa, 13042024 | 55.2 | 54.6 | 53.1 | 51.3 | 49.3 |

The full correction moved both sunset edits within one point of the starting face. Look at the eyes and mouth before accepting it. At sunset the average change in the labelled lips reached 31 luma levels out of 255, and pixels labelled hair changed too. The full correction on the last sofa edit darkened a face already slightly darker than its guide. At .60 the simple grid reduced the median absolute gap from 1.86 to 1.25, yet the lateral lighting difference on the sofa remained far off. These six inputs give no basis for a universal strength. The effect stays out of the default.

### Does the face need adjusting at all?

The matched patches and the two whole faces can disagree. After seeing the sofa failure we tried [requiring agreement](../../custom_nodes/as_inf_skin_response/local_shade.py) before adjusting. We attenuated a nominal .80 correction when either difference was small, refused opposite directions, and restricted the local variation. The thresholds are engineering choices from three scenes. Comparing with the unconditional setting also changes the local variation.

* **Six development pairs.** LSC adjusted both sunsets and one sofa shot. The other sofa result stayed intact. The flash shots changed by less than one point at baseline and the method skipped both.
* **Twelve other pairs.** LSD and LSE drew on existing plaza, beach, stairway, bus and bakery outputs. Three attempts had too small a face or too much movement. Five others lacked evidence. Four were adjusted. The median absolute face lightness difference on those four fell from 5.68 to 2.88. The beach adjustment was only .13 of a point. These are familiar scenes and some first renders repeat.
* **Seven adjusted faces overall.** All seven moved closer to the generated scene in median skin lightness measured with the second parser. Six of seven improved along each of the horizontal and vertical axes. Spread improved in five. The lighting estimates that select these cases and those used for evaluation are related, so a gain here does not establish a visual preference.

The sunglasses supplied a better failure test. We found black regions where there had been faint detail. LSG, LSH and LSJ compared three ways to apply the **same estimated change**. One adds L* directly. One eases it to zero from L* 32 down to 3. The last scales linear RGB by a bounded light ratio. The last two also preserve a one-code margin for nonzero channels. The [pixel audit](check_limits.py) verifies the original adjustment against 18 exact replays and counts crossings, including near-black values to catch clipping disguised by a one-code margin.

| Newly dark pixels over all matched pairs | Add L* | Ease through shadows | Linear light |
|---|---:|---:|---:|
| Completely black at native size | 798 | 0 | 0 |
| Maximum channel at most 7, native | 1,244 | 0 | 206 |
| Completely black after posting resize | 639 | 0 | 2 |
| Maximum channel at most 7, posted | 1,190 | 0 | 183 |
| Individual channels reaching zero, posted | 3,547 | 21 | 49 |

Easing through shadows preserves the most near-black detail on these shots. Both protected settings retained a similar change in median face lightness. Neither guarantees smooth transitions. Even with easing, the largest adjacent step in the applied luma adjustment was 13.3 levels. Eyelids, hair and mouth can still change. The setting is experimental and separate from Alex Light.

### Can the lighting fix stay inside the existing head edit?

[Alex Shade](README.md#open-alex-shade) makes both Light and a fourth version. The latter uses the protected rolloff at .80 and a scale of .10 times face width. An independent binary mask enforces the support of the existing guarded edit before resizing. This is separate from changing the light on the input portrait. The [COMPOSE limitations](https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/07860.pdf) describe colour shifts and multiple light sources. [SynthLight](https://graphics.cs.yale.edu/sites/default/files/synthlight_cvpr25.pdf) shows the importance of small occluding objects such as glasses. The much simpler correction here neither detects light sources nor re-renders cast shadows.

The [CPU replay](check_shade_ui.py) takes the exact branch of the workflow from the two input pictures through the head guard, compositing, light adjustment and both posting resizes. It uses 18 saved scene and edit pairs, including three cases with identity alone as the edited input. These repeat the earlier light study, so count them as a verification of the graph. The original and adjusted photos matched earlier tests exactly on 17 pairs. Both differed on the remaining beach pair because the new hair guard already changed the baseline. Its light correction skipped.

Seven corrections ran. In those seven a total of 99,386 native pixels changed. No changes were outside the guarded head or the adjustment area, no new individual channels reached 0 or 255 at native size, and no new completely black pixels appeared in the resized images. The extra mask excluded no changed pixels in this set. In all eleven skipped cases the native and posting outputs were identical to the respective Light outputs. This verifies the support and bypass on these inputs. It cannot certify the shape of the mask itself or tell us how a viewer perceives the lighting.

### Did the new controls survive a real browser run?

I loaded 12 workflow exports in Chromium and ran seven from the ComfyUI frontend. The [live check](check_shade_ui.py) matched all 36 layers on the three sliders in six of those runs. The seventh used the plain layout. All seven saved the scene at 1024 × 1280 and three posts at 1080 × 1350. The [gallery check](shade_gallery.py) verifies the PNG hashes, embedded graphs, crop equality in the plaza pair and settings. These UI replays are kept separate from the experiment counts.

| Input | Lighting decision | Changed pixels in the final post | Largest channel difference, out of 255 |
|---|---|---:|---:|
| Plaza, edit LoRA released | Head position or direction changed too far | 0 | 0 |
| Plaza, edit LoRA retained | Same guard | 0 | 0 |
| Sunset | Amount reduced to .741 | 13,628 | 27 |
| Painted stairs | Amount reduced to .026 | 0 | 0 |
| Beach | Amount reduced to .131 | 10,240 | 3 |
| Written bookshop request, plain export | Amount deliberately set to zero | 0 | 0 |
| No image and no request | Face too small | 0 | 0 |

The stairs adjustment was too slight to survive the saved 8-bit output. The mask changed the scene before this step. It still guided the early 3/8 steps inside a 2.4% selection and 5/8 elsewhere. The default produced a distant street scene with awkward shop lettering. No newly black pixels appeared in any of the seven post comparisons. Elapsed times were 131–275 seconds per submission on this 3090 Ti with the local cooling pauses and caching disabled. The guarded process group peaked at 18.0 GiB with no swap.

### Which stage lost the shadow in the live test?

In the fresh browser run at seed 27012026, the hat was shading the face before the identity edit. I checked the small patch on the upper arm in this particular frame. The [measurement](check_shade_posts.py) uses the same patch relative to the frame at each output size and checks the first scene's pixels before applying those coordinates. Both face parsers sample skin in the resulting image. Values below zero mean the face is darker than the shoulder in the displayed image.

| Version | Shoulder L* | Face minus shoulder, ResNet | Face minus shoulder, SegFormer |
|---|---:|---:|---:|
| Krea scene | 45.46 | −14.29 | −14.29 |
| With Alex | 45.45 | −2.07 | −2.09 |
| Light | 45.45 | −1.90 | −1.93 |
| Shade | 45.45 | −10.34 | −10.37 |

Most of the change happens on the first face edit. The lighting adjustment partly restored the darker face. Compared with Light, 13,628 posted pixels changed, inside a 124 × 153 rectangle. No new fully black pixels appeared, although two individual channels did reach zero after resizing. This comparison checks the broad brightness relationship. It cannot verify the physical directions of the shadows, judge the expression or tell us how convincing the face looks to a person.

## Does a camera LoRA act like a filter?

### What we are testing

The [Sogni example](https://blog.sogni.ai/blogs/krea2-film-loras/) compares two adapters on Krea, each alone and both together. Our [test](camera_style.py) uses the same camera weights on a different task. One fixed seed and prompt per scene, Krea 2 Turbo FP8, eight Euler steps, CFG 1, an aligned image with General Edit for five steps on the first three subjects and four on the other three. All results in this comparison precede Alex. The prompt stays fixed within each scene. There is no trigger word, face edit or extra finish.

Both adapters address the same 256 pairs of low-rank weights at rank 16. The [file check](camera_weights.py) gives raw update lengths of 55.69 for Lenovo and 83.92 for Canon. Their Frobenius cosine across those weights is .00554. These are measurements of the stored matrices. They do not predict how strongly either will affect a picture, or whether the weights will interfere. The combined experiment multiplies the phone weight by 1.6 and the Canon weight by 1.0.

We also tested the phone weight only after the reference phase. [A creator on FLUX.2](https://www.reddit.com/r/StableDiffusion/comments/1u13lev/i_split_a_flux_2_lora_into_composition_and_style/) found that even later style guidance could change objects. [ComposLoRA](https://arxiv.org/abs/2402.16843) tested alternating and simultaneous composition. These are different methods. Both gave us reasons to inspect people and objects when varying camera style.

### Which edges did the measurement see?

[Depth perception experiments](https://pubmed.ncbi.nlm.nih.gov/23550366/) show that local blur can change how deep the scene seems relative to its width. [Contrast also matters](https://pubmed.ncbi.nlm.nih.gov/32579675/). A broader edge can signal blur, a different object, or a shadow. [Independent tests of an edge-based blur measure](https://github.com/NTIA/NRMetricFramework/blob/master/documentation/ReportCPBD.md) found limited correlation with image quality across datasets.

Our [check](camera_edges.py) compares surviving edges at a fixed size of 960 × 1200, and separately counts how many edges each picture supplies. It uses [mutual nearest matching](https://docs.opencv.org/3.4.20/d3/da1/classcv_1_1BFMatcher.html) within small spatial, direction and contrast limits, followed by a neighbourhood check. A two-pixel shift of the calibration pattern left its median width unchanged. Applying a Gaussian with a 1.25 pixel standard deviation increased it by 1.96 pixels. A flat image, inverted contrast and half contrast all yielded too few matches to report a width. These [instrument checks](test_camera_edges.py) cannot establish what differences people will see.

### The camera also changed what was there

The first 18 [camera tests](camera_style.py) use the same camera adapters as the Sogni comparison above. The three photos here use **five** guided steps and three more steps without the reference. Each first take uses the same seed, 27012026. Numbers are changes in the widths of surviving edges in viewing pixels, with the percentage of the baseline edges that survived in parentheses. Positive means broader. The labels 1.2 and 1.6 set the strength of the Lenovo adapter. Canon is 1.0. The last row uses Lenovo 1.6 for only the last three steps.

| What changed | Stairs | Plaza | Beach |
|---|---:|---:|---:|
| Old control to new control | −0.001 (94%) | −0.003 (88%) | −0.003 (86%) |
| Phone 1.2 | +0.024 (58%) | −0.412 (40%) | −0.072 (36%) |
| Phone 1.6 | +0.164 (53%) | −0.274 (32%) | +0.120 (26%) |
| Canon | −0.109 (63%) | +0.237 (53%) | +0.023 (41%) |
| Both together | +0.134 (36%) | −0.164 (32%) | +0.216 (19%) |
| Phone at the end | +0.085 (59%) | −0.037 (45%) | −0.006 (32%) |

On the plaza both full phone settings narrowed the measured edges. On the stairs both broadened them. All 15 signs held with the looser search. Some shifts are tiny. The two-adapter beach pair retained just 484 of 2,570 baseline edges across 67 cells. It also changed the material around the tree, added green foliage and changed the background group. Only the matching parts of the picture contribute to the width change.

The first staircase render has one visitor in the bright opening upstairs, with nobody on the landing to the right of the woman. All four full-duration camera combinations put two people on that landing. The last-steps phone adapter left it empty. The prompt mentions visitors, so the [next comparison](camera_visitors.py) varies that sentence independently. The whole-frame measurements show why this is easy to miss. The estimated centre of the main face stayed near 51% of frame width in all six.

### What put visitors on the right landing?

The [18 repeat cases](camera_visitors.py) start with the same staircase and use “A second photograph a moment later” throughout. Each set of three uses no camera LoRA, Lenovo at 1.6 throughout, or Lenovo at 1.6 only after photo guidance stops. Both rows of a pair use the same seed. The only other difference is whether the ending includes “Other visitors stand in new positions.” Counts below are visual readings of figures on the right landing, including a partial person at the edge on the last seed.

| Seed | Sentence | No camera LoRA | Phone throughout | Phone at end |
|---|---|---:|---:|---:|
| 27012026 | With | 0 | 2 | 0 |
| 27012026 | Without | 0 | 0 | 0 |
| 13042024 | With | 3 | 3 | 3 |
| 13042024 | Without | 0 | 0 | 0 |
| 31102025 | With | 0 | 3 | 0 |
| 31102025 | Without | 0 | 0 | 0 |

With the sentence, the phone LoRA across all steps occupied the landing on three of three seeds. Without it, the landing stayed empty across all nine conditions. The three overlaps with the first camera test repeated the occupancy pattern. Their mean absolute channel differences were .29–.49 out of 255. This is a prompt interaction on one scene. Small groups emerged from an instruction meant to rearrange people already present. The original visitor at the window could still be seen when the landing was empty. A small mark on that visitor can help, with risks to the rail.

The [scene caption code](../../custom_nodes/as_inf_scene_lock/brief.py) already keeps this phrase out of **new take**. The **move visitors** option adds it. Check the first caption for mentions of people as well. If a location should stay empty, going back to **new take** is the least invasive starting point.

### What changed on a different set of photos?

The other 18 comparisons use four guided steps, the same seed as above and the same five adapter conditions. The last row uses the phone adapter on steps five to eight. Each first row compares an earlier render with a fresh control. Each later row uses the fresh control for that place. Numbers are the median paired change per cell, then the median across cells, measured in pixels at 960 × 1200. Parentheses give the share of the control edges we could match.

| What changed | Sunset | Red leaves | Sofa |
|---|---:|---:|---:|
| Old control to new control | +0.032 (65%) | +0.005 (63%) | −0.007 (91%) |
| Phone 1.2 | +0.249 (28%) | +0.154 (11%) | +0.134 (61%) |
| Phone 1.6 | −1.237 (27%) | +0.285 (8%) | +0.505 (49%) |
| Canon | −0.235 (32%) | +0.024 (16%) | +0.208 (45%) |
| Both together | −0.211 (26%) | +0.307 (5%) | +0.393 (42%) |
| Phone at the end | −0.029 (58%) | +0.397 (12%) | +0.436 (55%) |

All 15 directions held with a six-pixel search instead of three. **The largest change is easy to misread.** On the sunset at 1.6, 175 of the 180 matched edges were on the right, with just eight cells total. In the control the left side contains a second woman in almost the same outfit. She disappears in all four full-duration adapter conditions. An edge measurement cannot account for this difference.

In the sofa scene all five variants widened surviving edges. Measuring all edges separately can even give the opposite impression. For example, phone 1.2 reduced the unpaired summary from 3.49 to 2.79 while the paired measurement increased by .134. The dog, cushion and furniture change. The two statistics describe different samples.

The red leaves make a clearer test of pose. Look at where the extended arm crosses the left border. At native height 1,280, the [upper edge of the arm](check_camera_style.py) rose by **162 pixels** with either phone weight, and 177 with both adapters. It moved one pixel down with Canon alone and stayed at the original height with the late phone condition. The scan uses the first bright row in columns 10 to 18 against a dark background. Increasing the cutoff from 110 to 130 moved the combined result by six pixels and left the others unchanged. I chose this strip after inspecting this image. It measures that crossing alone and cannot replace looking at the pose.

Across all six settings the main face centre stays near 45% of the width here. A check limited to face position would miss the arm. Keeping a style adapter off for the first four steps helped on this one example. It also kept the second woman at sunset. The evidence supports keeping these adapters optional.

### Where did the other woman on the beach come from?

The [sunset repeat](camera_visitors.py) changes just two words in the written description. Every render specifies one adult woman on an empty beach. Each uses the same source, four steps with the photo and four without. Columns below count the visible foreground women, including a back view without a visible face.

| Seed | With her back to… | No camera adapter | Phone throughout | Phone at end |
|---|---|---:|---:|---:|
| 27012026 | her friend | 2 | 1 | 2 |
| 27012026 | the camera | 1 | 1 | 1 |
| 13042024 | either | 1 | 1 | 1 |
| 31102025 | either | 1 | 1 | 1 |

I inspected all 18 images. In both duplicates, two women wear very similar hats, striped shirts and green tops. Both pose estimators returned a single candidate for each of those two frames. On seed 27012026 the three overlap cases had the same counts as the earlier camera test, with mean absolute differences of .30 to 1.10 channel levels out of 255. The earlier cases helped us choose this question. The other seeds never generated the duplicate. The cautious conclusion is that this phrase can matter on this scene. The study does not measure a general risk for the word “friend”.

This was **my manual caption**. The saved browser run of Alex Shade already describes the woman's back relative to the camera. The two words don't need a global replacement. A literal friend is a valid request. If somebody outside the frame only establishes a direction, describing that direction directly can be enough.

The [OverReal evaluation](https://arxiv.org/abs/2611.16630) tests objects that are mentioned but should stay invisible. Our wording is more ambiguous. In [AuxBench](https://arxiv.org/abs/2612.22461), even the name of an artist could put an extra person in a picture. [SITUATE+](https://arxiv.org/abs/2612.21854) shows how the choice of automated counter changes the apparent results on objects. None of those studies tested this exact Krea editor, sentence and crop. They lend support to checking the picture directly even when a count looks correct.

## Does saying “phone” make a snapshot?

PA and PB use three text-only scenes, two seeds and six versions of each request. The only image input is Alex. The portrait contributes a quarter of the first prediction and all of the subsequent predictions. Each scene gets a basic description. The five alternatives add just a phone label, specific light sources, used objects, a framing request, or the three visible cues together. The phone label appears only in its own condition. All 36 first renders and posting conversions passed verification.

The [48-picture MotuArt comparison](https://motuart.com/guides/ai-photo-realism) used a different model and an AI judge. It grouped props and camera angle together. We tested the parts separately and measured what changed. A resemblance score compares only the face with six other synthetic Alex pictures. An increased score cannot tell us whether the image looks like a phone photograph.

| Words added | Head right of centre | Typical absolute line lean | Likeness increased vs base |
|---|---:|---:|---:|
| None | 4/6 | 0.12° | — |
| A casual smartphone photo | 3/6 | 0.64° | 2/6 |
| Light sources | 1/6 | 0.08° | 2/6 |
| Used objects | 3/6 | 1.04° | 5/6 |
| A little to the right, slight clockwise tilt | 6/6 | 8.65° on five readable views | 4/6 |
| Light, objects and framing | 6/6 | 1.20° | 4/6 |

Two of the five measurable framing-only views leaned anticlockwise. Another had too few qualifying segments. The head changed sides even when only the light was specified. The two cafés with light alone both acquired the orange lamp and wet window. In the second one she switched from looking towards the camera against a bright window at left to looking away with the window at right. A change in cheek brightness would mix a pose change with a lighting change. A [creator's light test](https://note.com/sakurano723/n/n8386915c2281) reports a similar difficulty.

**A small object can be a better starting request than an exaggerated camera flaw.** The umbrella, striped towel and crumpled napkin survived in both seeds in the objects-only scenes. Their precise positions and neighbours vary. The two hallway views put the umbrella under the door handle rather than clearly leaning against a door. The framing repeatedly included shoes despite a knees-up request. The tests show control over some content. Deciding which pictures feel ordinary still needs a viewer.

### How tilted are the actual phone shots?

I checked 98 distinct, licensed Wikimedia Commons images across the existing people, places, exposure and shadow groups. [The measurement](phone_roll.py) reads only the acceleration vector from the Apple maker note, following the [ExifTool field definition](https://github.com/exiftool/exiftool/blob/master/lib/Image/ExifTool/Apple.pm). It computes the angular distance from the nearest 90° orientation in the plane of the screen. I exclude missing fields, acceleration magnitudes outside 0.95–1.05 g and projections below 0.7 g. These are exploratory thresholds. Camera motion can still affect an accepted reading.

| Phone sample | Usable readings | Median | Highest |
|---|---:|---:|---:|
| People | 26 of 27 | 0.94° | 3.81° |
| Places | 15 of 21 | 0.73° | 2.06° |
| Exposure | 14 of 16 | 0.67° | 2.08° |
| Shadows | 24 of 34 | 1.29° | 4.48° |
| Combined | 79 of 98 | 0.82° | 4.48° |

On the **41** images with enough long near-vertical lines and an accepted device reading, the two magnitudes disagreed by a median 0.66° and up to 8.02°. The line estimate exceeded 5° four times even though no usable device reading did. This matters when comparing generated compositions using only lines. Perspective, slanted objects and later crops can separate the two. A Wikimedia sample is selective. These figures cannot define how much tilt counts as a realistic social photo.

## Evidence by trial

| Question | Controlled comparison | Observation | Limitation |
| --- | --- | --- | --- |
| Can a portrait change the clothes? | A and B use a fixed Krea scene and vary the identity input and adapter | A white shirt or dark shirt from the identity portrait could reappear. A crop reduced the problem on the beach. | Changing the portrait in A also changed expression. B isolates crop and wording more closely. |
| Can eye text override visible eyewear? | E varies only the eye colour clause in a Krea identity instruction, two scenes and three seeds each | Beach sunglasses were kept in 3/3 omissions and 0/3 explicit eye prompts. Both conditions kept the glasses in all three plaza seeds. | One fixed scene per location. This effect depends on the image. |
| Does more alignment guarantee a better scene? | D changes placement and reference weight | Strong alignment also retained a screenshot navigation mark. Quarter shifts produced structural discontinuities in some frames. | Shifted reference positions have no interpretation as percent visual similarity. |
| Does the Klein finish repeat? | A frozen Krea first pass with the Alex crop, K then F, plus three browser-exported UI replays | The three scene outputs in F repeat and the UI checks independently matched their corresponding K render pixel for pixel on this machine. | The original PNG is an 8-bit stage boundary. An in-memory connection can give a different result. |
| Does a lighting or pose instruction transfer? | F and H use three finish seeds with the same base image | The more specific light and hair prompts often kept a tied hairstyle. Flash and flare could obscure the face on the stairs. | The light treatment also changes clothing and pose wording. It cannot isolate lighting alone. |
| Do four portraits beat one? | G puts four views in a single identity latent, with other controls | The changes included an unwanted smile or different hair. The original hairstyle and gaze still require review. | We capped the grid at one megapixel, below the original community workflow, and the per-face pixel count changes. |
| Does a re-render change more than the codec? | Z saves the unmodified Klein frame, one VAE round trip and six sampled variants | Mean absolute channel change in 8-bit levels for beach, stairs and plaza is 1.8, 1.3, 2.7 for codec only and 13.9, 8.0, 19.9 for 0.33. | Difference measures change, without assigning quality. Only one fixed seed here. |
| Can a negative prompt affect the default Turbo path? | L varies negative text alone at CFG 1, then 1.2, on beach, kitchen and bus | The three CFG 1 pairs were pixel-identical. At 1.2 all three changed. Mean absolute differences were 24.26, 17.83 and 35.12 out of 255. | This is text-to-image with standard ComfyUI guidance. Editing, custom patches and higher guidance require separate checks. |
| Can the prompt introduce a visible phone? | P crosses two opening clauses and two ways to introduce the main subject on three beach seeds | The action “a friend photographs” put a visible phone in 5/6 frames. Starting the action with the woman yielded 0/6. Describing the camera as a phone in the first sentence was common to all 12. | Only one scene. Heading and pose also changed. The 12 frames share just three seeds. |

### Rechecking the photographer with an image

R repeats the beach edit on three matched seeds at 1024 × 1280. A visible foreground photographer appeared 3/3 times with the sentence specifying that a friend takes the picture and 0/3 when that clause instead described where the subject stood. The other four treatments also had no foreground photographer. In particular, mentioning a friend in a camera description did not guarantee the artifact. The active description of a second person seems more consequential on these inputs. Some backgrounds repeat. In the first seed, the short clothing request reproduced a group at the bar twice. The second seed repeats palm detail, which deserves separate review from people.

### Counting missing eyewear

[Two foreground parsers](eyewear.py) reproduce the 12 manual labels in E, where the accessory covers between 5.59% and 20.82% of the nominal face rectangle on outputs with glasses. The three missing pairs score zero. Using 4% as a threshold was a choice after inspection. These 12 images are calibration, and the methods share their class definitions. Clear lenses and edge views remain uncertain.

The [Omni v1](https://huggingface.co/cebeuq/krea-2-omni-v1) comparison OM starts with the generated J2 take. There is no eye-colour instruction. The prompt explicitly asks to keep sunglasses on the beach. The single view, three views, cropped three views and three variations with the recommended photographic adapters all lost the glasses in one seed. Visual inspection and both parsers agree. The short Klein instructions in J5 kept them on that same first render. This implicates the edit stage on this seed. The two pipelines also have different wording and latent sizes, so this alone does not establish a general model advantage.

### Is Krea using the portrait twice?

LT checks the [Earngenix reference latent recommendation](https://www.earngenix.com/tutorials/krea-2-character-consistency-comfyui) for the native Turbo path. The positive encoder saw a neutral synthetic Alex portrait, a request to keep her identity, and a written replacement scene. It never received a second photo. The three scenes are the beach, plaza and stairs. Each ran six ways, once each, at seed 27012026. The [trial](latent_trial.py) used 1088 × 1360, FP8 Turbo, Qwen3-VL 4B FP8 and Wan 2.1, with no adapter or automatic prompt writer. The linked guide also shows a square canvas, a different instruction and a BF16 model option. These results cover the native model path in this build.

| First pass | Observed shape of the result | Median seconds on the lab PC |
|---|---|---:|
| 8 steps, CFG 1, vision only | Two foreground women in all three | 32.3 |
| Add ReferenceLatent | Identical pixels in all three pairs | 32.6 |
| 12 steps, CFG 2.5, vision only | Two foreground women in all three | 95.9 |
| Add ReferenceLatent | Identical pixels in all three pairs | 98.4 |
| 8 steps with explicit index | Rectangular portrait laid over the new image in all three | 53.8 |
| 8 steps with index and zero time | Visible grid or mosaic in all three | 54.0 |

These are elapsed rendering times including thermal pauses. All 18 jobs ran without node reuse. The six ordinary on/off comparisons produced zero changed RGB samples. [ComfyUI's native implementation](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/ldm/krea2/model.py#L309-L334) has a condition on an active reference method. The default here is unset. Adding the extra connection alone is redundant on this setup. The two forced methods are positive controls for that code path. This observation does not generalise to the edit adapters.

**Why I excluded these frames from identity scoring.** Each duplicate put a large woman in the white T-shirt of the input portrait beside the other woman wearing the requested scene outfit. The size-based face counter reported just one prominent face for every duplicate. The second face was too small relative to the copied portrait. A high face similarity would be misleading. The [manual check](portrait_order.py) instead records the visible failure on all 18 renders and leaves all identity scores blank.

#### Give the scene a head start

[Rakshazi's guide](https://github.com/rakshazi/krea2-prompting/blob/main/references/reference-images.md) suggests holding back the visual input to mitigate doubled subjects. LD uses a single portrait and three written scenes. The first 1, 2 or 4 steps use the written scene alone. The remainder use LT’s original portrait plus instruction. We inspected the whole frames first. A visitor at the beach bar does not count as a second lead. The three text-only controls were also retained.

| First steps without portrait | Duplicate leads | Stairs | Plaza | Beach |
|---|---:|---:|---:|---:|
| 0, split at step 2 | 3/3 | Excluded | Excluded | Excluded |
| 1 | 0/3 | .380 | .412 | .276 |
| 2 | 0/3 | .376 | .299 | .230 |
| 4 | 0/3 | .322 | .275 | .237 |
| 2, single-subject wording in second part | 0/3 | .416 | .358 | .264 |

Values are median SFace cosine against six other generated Alex portraits. Compare within each scene. There is one seed per scene and no validated threshold. Covering the eyes or changing the head angle can move these numbers. Both glasses checks agreed with the requested presence or absence on the twelve delayed examples. A four-step wait weakened resemblance against the one-step version on each scene. The revised wording raised the score on all three paired two-step cases, a small exploratory comparison.

The doubled subject disappeared but the portrait still influenced the scene. All four staircase pictures show a white shoulder panel underneath an off-shoulder black dress. The beach series also shows white along the shoulder or collar. The plaza already asks for a sleeveless white top. On the beach the bottom right has a dark human-shaped shadow. Check how the hands meet the stair rail and how the fingers meet the waist at the beach.

The unchanged-conditioning split at step 2 differs slightly from the corresponding unsplit LT render. Absolute mean RGB differences in 8-bit levels are 1.47, 0.84 and 1.49 respectively. No nodes were reused. The split alone left the same two subjects. Only the two-step head-start trials share the exact same split boundary as this control.

#### Crop the portrait and repeat the timing test

LN repeats LD at the same seed. It takes the 640 × 640 square at (192, 16) out of the 1024 × 1024 front portrait to leave the shirt out. The same encoder rescales either square to the same size. This also makes the face larger in the encoder, so the intervention changes more than colour. The full-portrait repeat at two steps reproduced LD pixel for pixel on each scene.

| First steps without cropped portrait | Duplicate leads | Stairs | Plaza | Beach |
|---|---:|---:|---:|---:|
| 0, split at step 2 | 1/3 | Excluded | .365 | .275 |
| 1 | 0/3 | .392 | .359 | .174 |
| 2 | 0/3 | .354 | .371 | .243 |
| 4 | 0/3 | .331 | .265 | .219 |
| 2, single-subject wording in second part | 0/3 | .379 | .355 | .272 |

With the crop present throughout, the staircase still shows two women, both now wearing black. The plaza and beach are framed closer. Feet drop out of the plaza shot. Delaying the cropped portrait kept one lead in all twelve cases. The conspicuous white shoulder or collar from LD is absent on the four staircase and four beach retakes. The plaza outfit is already white. Both automated eyewear checks agreed with the instruction on all twelve delayed pictures.

Alex resemblance moved in both directions. The added single-subject words no longer improved all three two-step comparisons. The two-step crop kept the intended framing better than using the crop throughout. These are three written scenes with one seed, without a scene photo. Review `Portrait-arrival.jpg` before using this as a reference-photo recipe.

#### A separate reference adapter with a single portrait

RI follows [Krea 2 ReID](https://huggingface.co/yijunwang2/krea2-reid) with the author's conditioning path. The graph comparison and changes are in [the run notes](README.md). Each scene uses the same description and seed as the timing trial. Alex's portrait is the only photo. Changing to this graph also changes the model and encoding recipe, so RI versus LN does not isolate a training difference.

| Portrait or setting | Stairs | Plaza | Beach |
|---|---:|---:|---:|
| Head and hair | .301 | .372 | .089 |
| Whole portrait | .336 | .259 | .136 |
| Smaller crop | .302 | .381 | .128 |
| Adapter 0.7 | .401 | .326 | .188 |
| FP8 Turbo backbone | .387 | .386 | .121 |
| Name the woman in picture 1 | .217 | .443 | .118 |

These are median SFace cosines against the six other synthetic Alex pictures. Look across each column. The pictures with the large dark glasses obscure her eyes and the beach scores are low across the board. The highest plaza score coincides with the only head turn in the opposite direction and the only hand in a pocket. The instruction asked for a downward gaze to one side without specifying which side. No threshold here proves the likeness.

* One main subject in 18/18 by inspection. There are incidental people at the beach, as requested. Both parsers and visual inspection agree about glasses in all 18. The white T-shirt is absent from both sets of dresses even with the whole portrait.
* The beach has the small closed-mouth smile, sunglasses and hand on hip in all six. Using the full portrait raises the neckline almost to the throat and makes the thumb silhouette at the hip worth inspecting. The text asked for a green long-sleeved gathered dress, with no particular neckline.
* All six plaza pictures kept the shoes in frame. Only the 0.7 picture shows the blue and white ceramic railing. The other five show dark metal rails.
* Five staircase pictures show a raised foot crossed behind the supporting leg, including cropped feet. Only the explicit picture-1 version clearly plants the front boot on a step. The text asks for a bent knee and a hand on the rail, which allows the difference from the original pose.

Review `RI-plaza.jpg`, `RI-beach-head.jpg`, `RI-stairs.jpg` and `RI-stairs-boots.jpg`. One seed and a scene description leave the original photo's geometry untested. This is a reason to run the scene and portrait together.

#### Give the photographed scene two steps, then bring in Alex

RX keeps the written description for steps 3–8. Alex enters at step 3 except in the first control. Both the scene photograph in the Qwen prompt and the depth adapter are removed at the handoff. The scene and subject are produced on one canvas. Inspect the first four columns in `RX-stage.jpg` and all six settings in `RX-beach.jpg`, `RX-plaza.jpg` and `RX-stairs.jpg`.

| First two steps | Beach | Plaza | Stairs |
|---|---:|---:|---:|
| Alex and description throughout | 14.07 | 9.78 | 13.37 |
| Description only | 15.83 | 6.17 | 14.54 |
| Description and depth | 2.64 | 4.31 | 7.57 |
| Description and photo | 10.12 | 8.49 | 10.94 |
| Description, photo and depth | 2.45 | 1.93 | 4.23 |
| Short opening instruction, photo and depth | 6.11 | 2.51 | 3.03 |

Values are median joint displacement as a percentage of frame width with the Full estimator. For photo versus photo and depth, Heavy gives 9.7 → 1.7, 8.6 → 2.6 and 10.6 → 3.6. All six of those paired estimator readings improve in these three frames. The last row still uses a long, scene-specific text at the end.

* **Look at the hands.** With description, photo and depth, two estimators place the plaza wrists around 7–10% of the frame width away from their targets. The short opening version crosses an arm and puts one wrist about a quarter of the width away. The median for that picture still looks good.
* **Look at the room.** The short opening puts the stairs on the right, but adds a much bigger smile. Description and depth alone can put a standing woman at the bar without restoring the same camera height, roof or light. At the plaza, the ceramic railing returns even from words alone. Adding the photo puts the surrounding building back.
* **Look at the subject.** The single main woman and eyewear state are right across all 18 renders. The Alex comparison for description, photo and depth gives .251, .347 and .272. For words alone in the first steps it gives .228, .297 and .332. The staircase change is adverse. The face is small and the other two shots obscure the eyes, so do not select a default from the differences.

One seed, 1088 × 1360. The split control with Alex throughout differs from RI FP8 by 1.85, 1.74 and 1.49 code values per channel on average. These paths differ in sampler segmentation and the type of empty latent node. ComfyUI adjusts empty channels before sampling. The exact numerical cause remains unresolved. Use the split control within RX.

#### Can it work without a written scene description?

RY gives the encoder the same two photographs and short instructions at all three locations. First it sees the scene and a depth map guides the opening. At the handoff the depth guidance ends. The encoder now sees the portrait followed by the scene. The ReID adapter sees only the portrait as a reference latent. Both samplers continue the same image. See `RY-handoff.jpg` for the sources and generated scenes, `RY-plaza-head.jpg` for the change in angle and hair.

| Scene steps out of eight | Beach pose | Plaza pose | Stairs pose | Outdoor sunglasses |
|---|---:|---:|---:|---:|
| 1 | 4.78 | 4.19 | 3.02 | 1 of 2 |
| 2 | 3.62 | 4.52 | 1.98 | 2 of 2 |
| 4 | 1.71 | 2.82 | 1.17 | 2 of 2 |
| 6 | 2.50 | 2.33 | 1.46 | 2 of 2 |
| Two, then omit the scene picture and change the instruction | 2.70 | 3.68 | 1.87 | 0 of 2 |
| Scene throughout, no Alex | 3.25 | 2.59 | 1.62 | 2 of 2 |

Median displacement of the Full body landmarks, percent of frame width. All 18 files have a single lead. This first check uses seed 27012026. In the two rows with glasses lost at the beach, both visual inspection and the two parsers agreed. The no-Alex control gets no identity score.

* **Beach.** One opening step loses the sunglasses and the central bar. Two restores the glasses, hem and hand at the hip. At four, the palm, lamps, white skirt and stool return. At six it looks very close to the no-Alex control, including dark hair. A higher cosine in the held-out comparison for six than for two is a useful warning against choosing with this metric.
* **Plaza.** Head turn changes from about −1° after two steps to −38° after four. The latter is close to the −40° control. The change coincides with the return of a very dark ponytail. In both, one hand goes in a pocket instead of remaining raised. The worst fitted landmark error at four is over 15% of frame width despite the good median.
* **Stairs.** One step loses the discs. Two restores many, but gives the lead a much bigger smile and raises a shoe behind her. Four retains the decorative discs and the stair pose with lighter hair. Six brings back the brunette. Four reduces the largest fitted error from 13.69% at two to 2.33%. The bright upper window and the flash balance of the source still differ. Mean absolute block lightness error is at least 18 L* for every setting.

This tests the timing of a bundled change that switches the model patch, prompt and visual inputs together. It cannot say which conditioning signal causes the dark hair to return.

#### Two fresh seeds and the cost of waiting

RZ held the two pictures and automatic instructions fixed at seeds 13042024 and 31102025. All 18 frames have one clear lead. In each of six matched pairs, giving the scene three opening steps instead of two lowered the median body landmark displacement on **both** Full and Heavy. The gain on the second plaza seed was 0.03 points on Full, well within plausible tracker jitter. Four improved over three on only three of five complete pairs with each tracker. Both missed the same four-step beach frame. These are repeated measurements on three scenes, not independent samples of photographers or styles.

| Scene | Full medians, 2 → 3 → 4, seed 13042024 | Seed 31102025 | What the median misses |
|---|---|---|---|
| Beach | 3.07 → 2.40 → 2.18 | 8.83 → 2.41 → missing | A tricolour flag appears at three and four in both seeds. The palm lights and stool return. |
| Plaza | 2.90 → 2.16 → 2.03 | 2.65 → 2.62 → 2.81 | No raised hand in any of the six. Worst residual after fitting still exceeds 12% of the width each time. |
| Stairs | 2.31 → 1.77 → 1.85 | 2.99 → 1.44 → 1.37 | All keep discs and tights. The bright back window still disappears. |

Visual inspection found sunglasses on all 12 outdoor leads. One parser missed one thin pair. See `RZ-three.jpg` for two new three-step examples per reference and `RZ-plaza-head.jpg` for the hair.

`hair_light.py` compares median CIELAB lightness in hair and nearby facial skin pixels. Two independent parser architectures must agree on the hair region with at least 0.65 intersection over union. Erode class boundaries and require 90% of the measurement window in frame. On the plaza across RY and RZ, hair minus skin moves from −15 to −50, −21 to −35 and −21 to −38 between two and four. Both parsers agree on the direction in each seed. The stairs move about four to five points darker. The beach varies by seed. This can measure shadow, styling or exposure as well as pigment. It cannot establish whose hair was drawn.

**Working choice.** Three scene steps as a starting option, two for comparison if a dark ponytail returns. Four sometimes restores architectural detail. A pose score can conceal a changed gesture. None of these settings guarantees likeness or authorship of background details.

#### Does the actual One Take interface work?

I loaded [One Take](alex-one-take.json) in a browser against a separate ComfyUI 0.43 process. All 46 nodes resolved across 32 types, all four frontend exports retained the named control values, and their live schema matched the saved one. The trials used those exported graphs with the same seed 13042024. The lab runner saved intermediate stages under separate names. It omits the display-only comparison widget during API execution.

All 12 jobs finished. [The independent audit](check_one.py) verified 42 PNGs, including nine exact source crops, nine exact depth maps, twelve 1088 × 1360 native files and twelve exact Lanczos reductions at 1080 × 1350. All **three** blank-request photos matched RZ at three scene steps down to the last native pixel. The runs took 28–40 seconds each on this desktop with thermal pauses inside the sampler and a separate 35-second gap between jobs. This is a wiring and repeatability result.

The short requests still failed. The fixed-seed sheet `OU-replay.jpg` shows input, full depth with Alex off, three-step handoff with Alex and a blank request, and the same handoff plus an edit.

* **Beach.** The dress stayed green when asked for deep red. Red-dominant pixels were 0.0% and 0.4% in the top and bottom samples. The flag changed. A red garment in the background was already present in the blank control.
* **Stairs.** The top turned blue, the skirt stayed black. Blue-dominant pixels rose to 92.3% in the upper clothing region and stayed at 0% lower down. Both body landmark tracks also measured a large blue margin in the chest and zero in the skirt.
* **Plaza.** Both parsers and visual inspection still found sunglasses. The head turned slightly. The arm missed the lifted-hand pose even with Alex off.
* **No scene input.** The empty field yielded the bakery scene with and without Alex. A full description moved Alex to the grocery store with the requested yellow pullover and pears. See `OU-bakery.jpg`.

The different outcomes in [another multi-model editing test](https://note.com/mattariyukkuri/n/na16b13810840) make the case for checking multiple samples per instruction. [LOCI](https://arxiv.org/abs/2610.31950) separates target response from unrelated changes. [Reference K/V guidance](https://arxiv.org/abs/2612.19179) measures background preservation alongside edit fidelity. Those studies use other models. For this project a different background is intentional when making a new take. A further request to change one thing should be evaluated against that **new** image as well as against the original.

#### Can One Take be rebuilt?

I repeated the blank-request cases on an isolated checkout with only [the One Take installer](setup_one.py)'s six node packages, eight model and configuration files, the portrait and fresh output and user folders. The three private test photographs were copied to the input folder separately. I reused the local Python environment, the checked archives and reflinked model files on this machine. All eight remote asset endpoints returned the expected initial bytes. This tests the install layout and hash verification, including offline verification. A clean operating system, a complete network download and RunPod were outside this test.

A fresh browser imported the saved workflow, verified its exported API graph and queued the **actual** graph including both file outputs and the viewer. Beach, plaza, stairs and the no-photo bakery at seed 13042024 all completed. All eight saved files matched the corresponding OU render pixel for pixel. All four A previews matched their post file. With no photo the other preview repeated it. With a photo the B preview was the reference resized to the same 1080 × 1350 frame. The first-launch Templates window covered the first check on the beach. Dismissing it exposed the generated image first and the moving split in the plaza and stairs tests. The GPU process still used the lab's protective temperature pauses and its 24 GiB RAM limit. There were no server swap or OOM events.

#### Which part of the render resists the change?

OE kept the depth input and Alex portrait fixed. Only the scene image seen by the vision encoder changed. Here “opening” means three steps and “later” means the other five. The higher-detail opening has a 1145 px long-edge cap. The later encoder has its own area ceiling of 384², even if supplied the entire photo. The smaller input in these four conditions has a 256 px long edge. All three full controls reproduced the earlier OU edit exactly.

| Smaller scene input | Beach dress | Stairs dress | Plaza glasses |
|---|---|---|---|
| Neither phase | Green | Blue top, black skirt | Stayed |
| Later only | Green | Blue top, black skirt | Stayed |
| Opening only | Red, extends below frame | Blue down to hem | Stayed |
| Both | Red, extends below frame | Blue down to hem | Stayed |

Two additional conditions kept the glasses too. With both caps at 128 px, the beach bar was largely lost and the restaurant became a different carpeted staircase with a second woman in blue. Dropping the second scene image after the opening also changed the wording, so that comparison is descriptive only.

At the 256 px opening, the beach upper and lower garment patches both exceeded 98% red-dominant pixels. On the stairs the clothes parser included tights under the skirt in its lower sample. Both pose trackers instead found a blue margin of at least 77 levels in the four fixed garment samples in the opening-only case. The lower two samples were at zero for the full input. Both pose tracks were unavailable in three of the six beach outputs. Their missing scores stay missing.

OH adds the important blank-request controls at the same seed. The long hem already appeared at the smaller opening size before asking for red. An orange dress on a bystander becomes red in the requested scene. On the stairs, asking for blue also replaces a bright decorative wall with a dark red one. This request changes the entire instruction from preservation to editing, so these are net effects of using the request field. [ColorCtrl](https://arxiv.org/abs/2508.09131) includes similar target selection failures on other models. The practical check is to compare changed and unchanged renders at the **same settings**, then inspect the person, the crowd, the clothing boundaries and the lighting separately. One seed cannot establish how often any outcome occurs.

#### How much of the scene changed with a short request?

All three OH higher-detail blank controls reproduced OU exactly. I compared the 12 OE and OH frames with matched input resolution, sampling layout and seed. [The calculation](interference.py) averages each RGB channel within 32 × 40 px spatial cells before comparing the two outputs. Only whole cells outside a five-percentage-point expansion of the intended target count as distant. Units are mean absolute channel differences on a 0–255 scale. This screen includes shifted shadows, expression, pose and clothing outside a fixed window. It does not identify individual bystanders.

| Scene | Full detail | Smaller later only | Smaller opening only | Both smaller |
|---|---:|---:|---:|---:|
| Beach | 10.48 | 11.03 | 28.96 | 29.05 |
| Stairs | 16.25 | 16.37 | 20.00 | 19.45 |
| Plaza | 8.58 | 9.19 | 40.04 | 39.72 |

On the plaza, a short request to reveal the eyes and look down changed the clothing, head direction, people and buildings far more at smaller opening sizes. **All six versions retained the glasses.** A bigger output change is weak evidence of a successful edit.

#### Did naming the hair colour help?

OH also compared two versions of the entire final instruction. One calls for light blonde hair and attributes the facial features to the portrait, while the other simply names the woman in that picture. The opening did not change. At the higher resolution the two hair parsers measure increases of about 5–6 lightness units on the beach, 6 on the stairs and 6 on the plaza. Across both input sizes, hair brightened in all six paired frames in both masks. The most obvious outdoor change is in the highlights. Plaza hair can still look dark. The change to the late instruction included wording about the camera and person. Only a narrower comparison could attribute it solely to a hair adjective.

Hair-to-skin contrast also illustrates a measurement trap. On the stairs the lower-detail opening changes estimated **skin** lightness from about 47 to 68 while the hair drops only from 29 to 27. Much of the apparent relative darkening in that case is an exposure change. With smaller openings the plaza head becomes nearly frontal and the hand moves to a pocket. The beach motion tracker had too few crops for three lower-detail openings, even though the glasses parsers worked. These are exploratory observations at seed 13042024.

#### Can a new outfit stay local during generation?

LM uses [two partial predictions](README.md#compare-partial-predictions-before-decoding) at the same seed. One sees the high-detail scene and a blank request, the other sees the smaller image with the edit. The chosen part of the second prediction joins the first one after step three of eight. The final five steps receive the request everywhere. Even a small mask can therefore influence the rest of the picture. See [the fork and controls](region_trial.py) and the related [DiffEdit experiment](https://arxiv.org/abs/2210.11427) for context. The boxes here were fixed in advance for these three 4∶5 inputs.

The three whole-image controls reproduced OE's smaller opening **pixel for pixel**. The baseline for the table is the ordinary high-detail blank generation OH, with the same seed 13042024. These are distant mean colour differences on the 0–255 scale defined above. They include changes from lowering the resolution of the edit branch and changing the prompt.

| What the edit could change before step four | Beach | Stairs | Plaza |
|---|---:|---:|---:|
| Nothing, request only in the final five steps | 5.60 | 4.12 | 3.43 |
| Entire image | 37.77 | 46.81 | 33.41 |
| Entire image, half of each prediction | 25.85 | 30.11 | 19.78 |
| Target area | 7.28 | 4.85 | 4.14 |
| Target with room around it | 11.33 | 7.03 | 4.26 |
| Target area, share the first step | 7.06 | 3.89 | 3.17 |

With the small boxes the main dress turned red at the beach and blue on the stairs. Both pose trackers found the new colour across all four sampled garment areas in both scenes. The beach hem stayed near the original length and the bright stairwell stayed bright. Both dresses changed shape at the shoulders. The beach image acquired a light bag, a background skirt changed colour and the stairs gained a red shape behind the discs. The wider beach condition produced a dark bag and changed more of the crowd. Inspection of the plaza is decisive. All six kept the sunglasses, including all three regional variants. We can make a large change to the eye area simply by moving the head. This did not remove the accessory. A colour request and an object removal need separate success criteria.

#### Six other compositions

XA gave [six previously generated inputs](README.md#six-more-compositions) the same blank request at a fresh seed, 900127. Each had one scene-only control and two takes introducing Alex after three or two of the eight steps. All 18 submitted graphs, native frames and posting copies matched the expected graph layout, image dimensions and resampling. The source pictures themselves contain defects. Inspect these in the gallery before interpreting an edit.

| What moved | Earlier synthetic input | Scene only | Alex after 3 | Alex after 2 |
|---|---:|---:|---:|---:|
| Kitchen smile coefficient | .69 | .87 | .80 | .41 |
| Kitchen jaw opening | .07 | .08 | .02 | .00 |
| Kitchen eyelid closure | .39 | .42 | .14 | .10 |
| Bakery horizontal turn | −33° | −37° | −39° | −6° |
| Grocery horizontal turn | −42° | −45° | −47° | −47° |
| Shoulder selfie horizontal turn | 46° | 33° | 31° | 32° |
| Low selfie tilt | −13° | 2° | 2° | 1° |

These are relative measurements from the [face landmark model](motion.py). A smile, visible teeth and squeezed eyes are separate details. The scene-only kitchen frame retained the laugh and the three-step frame retained a smile. The two-step version closed the mouth. The bakery subject at the door turned toward the camera after two steps despite nearly identical arm and leg positions. On all nine kitchen, bakery door and grocery renders, both body estimators put median landmark displacement under 2.1% of image width. Look closely at the fingers around the bag and fruit. Nearby wrists do not guarantee a plausible grip.

The low-angle selfie was already level before adding Alex. All three over-the-shoulder outputs still turn but show more shelves and invented lettering on the menu. Both pose estimators abstained on the two selfies. The bus scene kept a foreground pair near the bus door and is unsuitable for a single-person face or body measurement. The suspected identity landing on the wrong person still needs visual review.

Comparing the synthetic Alex portraits only, all five measurable scenes had higher median similarity to the six other Alex portraits after the two-step opening than after three. The biggest change was the bakery (.276 to .394). The head turned toward the camera by 33° at the same time. A more front-facing result can score better while missing a requested pose. We exclude the bus pair and the scene-only controls.

#### A laugh and a low viewpoint need different changes

XB repeated all six three-step openings with a blank request, then supplied a sentence about the action in the last five steps only or throughout. Every blank control matched XA pixel for pixel. [The prompts](stress_trial.py) also mention some lighting or clothing. A nonempty request changes the instruction around the user's words as well. This is a workflow comparison with one seed per image.

| What the scene showed | Input | Blank | Last five steps | Throughout |
|---|---:|---:|---:|---:|
| Kitchen jaw opening | .07 | .02 | .07 | .05 |
| Kitchen eyelid closure | .39 | .14 | .49 | .44 |
| Kitchen head tilt | −7° | 4° | −7° | −6° |
| Shoulder selfie horizontal turn | 46° | 31° | 31° | 48° |
| Low selfie head tilt | −13° | 2° | 1° | 5° |

With the words in the final five steps, the woman in the kitchen showed a broader laugh with narrowed eyes and an open mouth. The blank frame already showed **some teeth**. The glass, sleeve and fridge also change, even with the late cue. Median similarity to six synthetic Alex portraits was .271 for blank, .270 for late and .301 for both phases on this kitchen frame. Inspect the expression in addition to those numbers.

The shoulder turn approached the original horizontal angle only when described from the start. Similarity to the other portraits then fell from .358 to .257 and the expression flattened. All three kept an invented menu. On the low selfie, describing the underside of the jaw and ceiling gave the model more ceiling to draw, yet none of the three reproduced the original view up at the face. The fitted head tilt can change because either the camera or the head moved.

Two frames stood out to the human reviewer of this sheet. The first was the **input** low-angle selfie (SF, Krea Turbo without a persona reference, FP8 Qwen encoder, seed 27012026). The second was **Alex with a late instruction** in the shoulder selfie (XB, BF16 Qwen encoder, seed 900127). The latter had the less exact horizontal turn of the two instructed variants. The comments were about photographic appearance. How closely an image resembles Alex, its believability as a phone photo and how well it repeats a gesture need separate judgments.

#### Which changes held up on two new seeds?

XD repeats the three rows above with seeds 900253 and 900437. Each condition keeps the same original synthetic scene. **The eyelids respond late, the shoulder responds early and neither instruction fixes the low angle.** All 18 new generation graphs and 36 PNG files passed the replay checks. Inspect the complete rows in `XD-900127.jpg` (the original XB run), `XD-900253.jpg` and `XD-900437.jpg`, plus `Alex-laugh.jpg` and `Alex-shoulder.jpg` for face crops.

| Three-seed median | Input | Blank | Last five steps | Throughout |
|---|---:|---:|---:|---:|
| Kitchen eyelid closure | .39 | .13 | .43 | .44 |
| Kitchen jaw opening | .07 | .02 | .07 | .05 |
| Kitchen head tilt | −7° | +2° | −2° | −4° |
| Shoulder selfie horizontal turn | 46° | 31° | 31° | 46° |
| Low selfie head tilt | −13° | +2° | +1° | +4° |

Both timings increased the eyelid closure signal in all three pairs. In the middle row the mouth barely changed. Giving the instruction throughout brought the shoulder turn within three degrees of the input in all three frames. The similarity score to the six other Alex portraits then dropped in every pair, with a median change from .346 to .257. The best setting for copying the turn could make the likeness less recognisable, and the measurement itself is sensitive to pose. The source self-portraits lack sufficient body landmarks for either tracker. Keep them out of body-error statistics. This tests repeatability across different noise with the same three pictures. It gives no success rate on new scenes.

### Can two vision inputs produce a single photograph?

VX adapted [KonokoAz’s character and pose workflow](https://github.com/KonokoAz/ComfyUI-Krea2-Reference/blob/master/workflows/krea2_reference_character_pose.json). We gave the scene ownership of the clothes and the first portrait ownership of the face and hair. The original demonstration gives the character ownership of the clothes. The image is vertical here. We used the vision encoder alone, with its layout split set to zero.

On one seed across three scenes, **0 of 15** dual-reference renders gave a usable single composition. Eight had a large overlay, three a duplicated subject, three a grid or split view, and one lost the scene. The face detector counted just one prominent face in 14 of those failures. It would have scored a pasted version of the portrait. All 15 were excluded from identity comparisons. The three scene-only controls produced one coherent scene apiece, although their poses and wardrobes could change.

The [source documentation](https://github.com/KonokoAz/ComfyUI-Krea2-Reference/blob/master/README.md) specifically warns about collages and suggests giving text a head start. Its optional trained adapter is a separate claim. We could not verify the named file, and the [open thread about where to find it](https://github.com/KonokoAz/ComfyUI-Krea2-Reference/issues/1) points to other edit weights. This test says nothing about a verified copy of that adapter.

### How long should the portrait stay active?

For XC the request stayed empty. Instead of the usual portrait over the **last five** steps, two versions supplied it only in steps 4–5 or 7–8. The scene image and depth guide filled the other steps. [IdGlow](https://arxiv.org/abs/2603.00607) motivated a timing check, with an important qualification. Their intervention changes training. This one changes which image the model sees during generation.

| At seed 900127 | Steps 4–8 | Steps 4–5 | Steps 7–8 |
|---|---:|---:|---:|
| Kitchen, fitted head tilt in degrees, input −7 | +4 | −5 | −6 |
| Kitchen, eyelid closure, input .39 | .16 | .43 | .39 |
| Kitchen, jaw opening, input .07 | .02 | .07 | .09 |
| Looking back, horizontal turn in degrees, input 46 | 30 | 33 | 32 |
| Looking up at the face, tilt in degrees, input −13 | +2 | +2 | +2 |

Both shorter options brought back the open laugh. Neither reproduced the view from below. The unprompted shoulder smile decreased. In four of the five single-subject scenes, **both** shorter options scored lower against the Alex portraits than the five-step option. The exception was the grocery shot. The two people and reflection in the bus scene make assignment ambiguous. A second seed is needed before treating a timing change as useful.

Every XC graph makes three sampler calls. The five-step control splits the portrait phase after step 5. This extra boundary alone changed all six controls vs XA, averaging **0.51 to 0.80 levels per channel** on 0–255, with isolated differences as large as 167. The graph uses [Wan21 normalization](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy/latent_formats.py) and [flow rescaling](https://github.com/Comfy-Org/ComfyUI/blob/v0.43.0/comfy/model_sampling.py) at a boundary. Roundoff is plausible. This comparison alone cannot establish the cause. The last-only split is a step later, which leaves this small confound. Avoid claiming pixel equivalence across splits.

### Why the view from below disappeared

The preferred SF frame and its recreations differ in the face itself. In the source the outer eye corners spanned 34% of the frame width and the fitted nose point lay 42% of the way from eye line to lips. Even the **scene-only** replay gave 29% and 59%. The two-, three- and five-step comparisons also lost that perspective. Supplying the written camera cue throughout produced more visible ceiling and **smaller** apparent eye separation at 25%.

The [projection check](face_view.py) now uses three distinct crop sizes for that selfie. Earlier fixed margins all reached the same short edge, so a zero spread could simply mean three identical crops. Rechecking with different scales changed the source tilt estimate by half a degree. YuNet's coarser inner-face points gave 57% vs 59% and do **not** show the same separation. No automatic angle rule follows from this.

[Real camera measurements](https://onlinelibrary.wiley.com/doi/full/10.1002/lary.30935) and [portrait reconstruction experiments](https://arxiv.org/abs/2302.12253) give reasons to separate head tilt, subject distance and framing. A [phone camera can also correct perspective locally](https://research.google/pubs/distortion-free-wide-angle-portrait-on-camera-phone/). No particular ratio certifies a phone capture or recovers the true focal length.

#### Does the text encoder explain the lost viewpoint?

SF and OT repeat the six bakery prompts with no portrait. SF uses the earlier Turbo recipe with the FP8 text encoder. OT uses the One Take interface with BF16 and Alex switched off. OS uses the same interface as OT with Alex on from the first step. The matched comparison is OT against OS. It changes the portrait, edit adapter and short identity instruction together. All three groups used the same three seeds at 1088 × 1360 with no input scene photo.

| What the request asked for | Earlier recipe SF | Alex off OT | Alex on OS |
|---|---:|---:|---:|
| View from below with the underside of the chin visible | 3/3 | 3/3 | 0/3 |
| Back facing camera, chin turned over the shoulder | 3/3 | 3/3 | 0/3 |
| Visible extra phone when the text says she holds one | 3/3 | 3/3 | 0/3 |
| Visible extra phone with the chin and ceiling wording | 0/3 | 0/3 | 0/3 |

With the same BF16 encoder and ceiling wording, the median fitted tilt across the three seeds moves from −17° to +4°. With the back turned, median absolute head turn falls from 44° to 19°. These estimates use the three crop sizes in `face_view.py`. Head turn is only part of the change. In `Alex-on-off.jpg` look at the orientation of the sweater and the area of back visible over the shoulder. Both no-portrait recipes also retain the unwanted second phone when the request describes a device held under the face. The Alex recipe produces less of this error at the cost of the requested angle.

Across all six descriptions the [phone comparison](person_light.py) also shows much less variety. The middle half of usable face widths spans 382–509 pixels with Alex off (16 measured) and 389–428 with Alex on (18 measured). These are different faces, subject sizes and poses in one bakery. This test cannot assign the change to a skin texture filter or establish that matching a width distribution makes a believable photograph.

#### How early does the portrait change the viewpoint?

In the bakery test, withholding the portrait for **just the first step** let the subject turn her back in all three shoulder shots. Giving Krea two text-only steps restored the stronger view from under her chin in all three low-angle shots. The camera, pose and likeness moved together. After a longer delay the woman often resembled the one generated from text alone, even though Alex was the only picture supplied.

The two sheets `CT-ceiling.jpg` and `CT-twist.jpg` show all 36 renders, with fixed seeds down the page. OX and OP use the same eight-step Euler schedule throughout. During an initial text-only phase, both the Alex edit adapter and portrait instruction are absent. When the portrait arrives the adapter and short instruction arrive with it. These are medians over three seeds **per shot**.

| Steps before Alex | Low view, estimated tilt | Low view, Alex score | Low view, resemblance to text-only woman | Shoulder, absolute turn | Shoulder, Alex score | Shoulder, resemblance to text-only woman |
|---|---:|---:|---:|---:|---:|---:|
| 0 | +4° | .374 | .552 | 19° | .307 | .404 |
| 1 | −9° | .281 | .605 | 36° | .293 | .530 |
| 2 | −16° | .243 | .848 | 43° | .299 | .835 |
| 3 | −17° | .289 | .892 | 44° | .320 | .918 |
| 4 | −17° | .280 | .926 | 44° | .310 | .916 |
| Text only | −17° | .214 | 1 | 43° | .253 | 1 |

The [comparison](camera_change.py) uses six separate fictional Alex portraits for the Alex score, and the same prompt and seed without Alex for the other score. Each is a cosine similarity. These numbers are sensitive to viewing angle. They cannot establish who a person would recognise or whether the image looks like a real photo. For example, after three steps the shoulder shot has the highest median Alex score **and** looks very much like the text-only woman by this measure. The one-step shoulder shot at seed 27012026 adds a phone in her hands. Check unrequested objects and gaze separately.

Both controls split after step two. Repeating the same inputs on either side of that boundary changed image values slightly compared with uninterrupted sampling. Mean absolute differences ranged from 0.58 to 1.90 levels per channel on 0–255 without the portrait and 1.24 to 2.48 with the portrait. The contact sheets show similar body orientation on these controls. The one-, three- and four-step tests also move the split location.

#### Which portrait input pulls the camera around?

The strongest shift coincided with putting Alex's portrait into **Qwen's visual input**. Removing that image from the text encoder let some poses come back, but resemblance to Alex generally fell back toward the text-only result. A phrase telling the model to use Picture 1 explains little of the effect in these two setups.

OC and OI split the paths of the [Ostris edit encoder](one_trial.py) in a single eight-step render without a scene photo. All rows except plain Turbo use the same ReID adapter and model patch. VAE only supplies a latent copy of the head to the image model. Vision only sends the photograph through the multimodal text encoder. This also adds the image marker required by that encoder. Both inputs use the same cropped portrait. Only the last row explicitly requests the woman from Picture 1.

| Input to the render | Low view, estimated tilt | Low view, Alex score | Shoulder, absolute turn | Shoulder, Alex score |
|---|---:|---:|---:|---:|
| Plain Turbo | −17.2° | .220 | 43.6° | .220 |
| Adapter without image | −18.4° | .203 | 31.5° | .246 |
| VAE only | −18.0° | .206 | 31.2° | .223 |
| Vision only | +2.0° | .333 | 22.9° | .347 |
| Both inputs | +3.7° | .338 | 23.8° | .323 |
| Both plus the usual instruction | +4.0° | .386 | 19.0° | .305 |

These are three-seed medians per shot. All six plain controls matched OT exactly and all six ordinary portrait controls matched OS. The vision-only score exceeded the text-only score in all six pairs. VAE only exceeded it once. Relative face angle itself affects that score. The adapter alone also changes the composition, particularly the third shoulder shot. Treat this as a reason to test **when** to give the encoder a portrait and which view to feed it. There is no evidence here of a universally better input. Inspect `CV-ceiling.jpg` and `CV-twist.jpg` before using the numbers.

#### How little portrait influence will the first step tolerate?

In the bakery, the **sweater and the near shoulder** tell the story. In all three rows of `CF-twist.jpg`, the subject has her back to the camera at 0 and 25%. At 50% the chest is facing the camera. The two higher weights keep that change. Even the partial turn of her head is smaller. One of the 0% frames has an extra phone which disappears at 25%.

These are 36 new frames from OQ and OY. With no scene photo, start step one twice from the same noise. Combine the two proposals in a constant proportion everywhere, then use Alex for all seven remaining steps. This varies the whole portrait route, which includes the adapter and the instruction. Only the text-only control skips the portrait for all eight steps. The six zero-weight pictures matched the earlier one-step delay exactly. Splitting the plain text sampler at step one changed the output by 1.52–4.97 of 255 RGB levels on average per frame against the uninterrupted sampler. We therefore use the split text control for each pair.

| Portrait weight on step one | Shoulder, absolute turn | Shoulder, Alex cosine | Low view, estimated tilt | Low view, Alex cosine |
|---|---:|---:|---:|---:|
| 0% | 35.9° | .293 | −8.6° | .281 |
| 25% | 33.3° | .359 | −9.5° | .358 |
| 50% | 25.0° | .323 | +0.9° | .304 |
| 75% | 20.3° | .302 | +4.9° | .370 |
| 100% | 19.1° | .299 | +4.7° | .396 |

These three-seed medians suggest trying 25% for the turn. At that weight the lowest-scoring chin shot has a **lower** Alex cosine than the same-seed picture made without Alex (.183 vs .209). One chin shot also becomes an eye-level close-up. Check `CF-ceiling.jpg` before using this for a low view. There is no direct interpretation of the weight as a percentage of likeness.

#### Does the shoulder turn hold up outside the bakery?

TV kept the camera instruction and changed the setting and seeds. Each frame has one clear lead. Six new rows used the same portrait for steps two to eight. Only the contribution of the portrait branch in the **first** step varied. All 18 posting files matched a single Lanczos downsample of their native renders.

| Scene | Median absolute head turn, 0% | 25% | 50% |
|---|---:|---:|---:|
| Tram stop at dusk | 38.2° | 35.9° | 18.5° |
| Crossing at noon | 37.3° | 35.7° | 33.3° |

At 25%, all six pictures showed a back and a head turned toward the camera. The turn stayed to the same side as at zero in all six. At the tram stop, all three 50% cases showed the sweater front. At the crossing, two 50% images still clearly show her back. In the third the head changed side and the shoulder faces the viewer. Head angle and body orientation are separate observations. The estimated absolute head turn decreased from 25 to 50% in all six pairs. The held-out portrait comparison rose in four of the six, including all three crossing shots.

The three seeds repeat across both settings. A clock becomes a sign at the stop and illegible markings remain around ticket machines. The 25% setting is a useful candidate for a look-back shot, with no universal transition at 50%. This first-step fraction applies to these **prompt-only** tests. It does not specify how closely a scene should resemble an uploaded photograph.

The human reviewer picked two of the nine tram frames for their natural pose. The two were the first row at 0% and the second row at 50%. One shows the shoulder from behind and the other has an arm toward the camera. The reviewer felt they looked like a picture taken by somebody else or a selfie. Both won despite a single instruction for an over-the-shoulder selfie. This is feedback on plausibility, distinct from the tests of maintaining a written pose or resemblance to the other portraits. The viewer had seen the labels.

#### Does it work for low angles in another location?

TW repeated the same three first-step fractions and seeds at a record shop and a parking garage. All 18 frames had a single lead. At the record shop the three estimated pitch angles changed from −29.7°, −19.4°, −18.3° with zero first-step portrait contribution to −2.9°, −10.5°, −3.3° at half. The projected nose position moved down in the face in the same three pairs. A second landmark model agreed on the direction. At half, all three record-shop faces moved closer to the held-out portraits than at either lower setting.

The garage gave a much smaller change. Each zero-to-half pair changed the estimated pitch by at most 1.5°, and the separate landmark check hardly moved. A portrait can affect an unusual view. The effect size depends on the scene. The angles describe head pose relative to the lens. We cannot recover the actual camera height from these measurements.

#### Is everything too sharply focused?

This varies by image and by distance. In the bakery shoulder views the median visible face width was almost identical with and without Alex, **388 vs 389 pixels**. Distant edges were narrower in every Alex version, with a median of **3.17 vs 4.34 pixels**. Restricting contrast to 64–119 levels gave 2.87 vs 4.35. The composition and the pose still changed. Subject-to-camera distance is only one possible explanation.

Across 183 frames the [focus study](focus_planes.py) looks at the distance of each isolated edge relative to the main face, avoiding depth boundaries. It uses the median 15–85% transition width within each 40-pixel square and then the median across squares. The normalized depth spans the median around the eyes to the far 2nd percentile in each image. These are relative, predicted planes. A distant wall can have different texture and contrast from hair or skin. A wide edge can itself be a shadow. This method does not recover the lens or assign a realism score.

At 1080 × 1350 with a main face 300–499 pixels wide, six of nine real iPhone front-camera controls had enough usable edges for both distances. The median distant width was 4.05 pixels. Four of six rear-camera controls passed, with median 6.88. Capture distance, scene, camera mode, processing, compression and missing measurements all limit the comparison. The rear examples may include synthetic Portrait mode. The same test found 4.21 in ten of twelve OT frames and 2.84 in eighteen of eighteen OS frames. **Do not force all backgrounds to one target.** The extra-sharp shoulder shot in XB measured 1.91 and a view of market produce already measured 4.87.

The direction of the complaint varies in the field. [Krea users](https://www.reddit.com/r/StableDiffusion/comments/1ujid04/krea_2_prompt_adherence/) report difficulty removing background blur. [A viewer](https://www.reddit.com/r/isitAI/comments/1yfzdzr/are_these_ai_generated/) called out excessive uniform focus alongside other issues. [A photographer](https://note.com/neko_lab2025/n/n6867262ea1fa) still saw a cutout around the person after trying to match focus at a railing. The [DXOMARK protocol](https://www.dxomark.com/evaluating-computational-bokeh-test-smartphone-portrait-modes/) evaluates the transition between depths and the quality of boundaries. Its target is an intentional portrait effect.

The first BKN and BKW experiment uses the [same saved pixels](focus_trial.py) at three settings. A small defocus disk grows with relative depth behind the face and the apparent size of the head. All settings preserve a band around the subject. These are extra amounts of spread on top of existing softness. They are experimental, and disabled by default. The [paired measurement](focus_pairs.py) locks each edge position and direction, head location and depth to the original. It keeps only profiles measurable in all three versions. Widths here can differ from measurements that select edges independently above.

| Group and treatment | Subject plane | Middle distance | Distant | Distant fine variation |
|---|---:|---:|---:|---:|
| Six close views, unchanged | 5.69 | 4.62 | 3.56 | .69 |
| Light | 5.69 | 4.68 | 3.84 | .37 |
| More | 5.69 | 4.69 | 4.57 | .28 |
| Six wider views, unchanged | 4.51 | 3.33 | 2.55 | .54 |
| Light | 4.51 | 3.32 | 2.67 | .35 |
| More | 4.51 | 3.33 | 3.12 | .30 |

First three columns are the median widths in posting pixels. Last column is median high-pass standard deviation in low-variation patches, in 8-bit grey levels. It mixes noise and actual texture. The light setting left the measured eye strip byte-identical on all twelve examples. On two close shots the stronger setting changed points near the edge of this strip by up to four levels. The effect on the wire rack is visible in `Focus-38-detail.jpg`. Some loose hairs against the window also soften. The backgrounds lose fine texture, especially on the second and third shots. [Wadhwa et al., figures 12 and 14](https://graphics.stanford.edu/papers/portrait/wadhwa-portrait-sig18.pdf) distinguish foreground bleed from an abrupt change in noise. [Google's later Pixel selfie method](https://research.google/blog/accurate-alpha-matting-for-portrait-mode-selfies-on-pixel-6/) tackles the hair boundary using fractional opacity. These are reasons to test the two changes separately.

#### Can we keep strands of hair and still soften the street?

Yes in this example. The first row of `Flyaway-more.jpg` shows how much the window frame affected the result. The [detail experiment](../../custom_nodes/as_inf_scene_lock/detail.py) uses a [MODNet matte](https://github.com/ZHKKKe/MODNet) with local edge guidance restricted to the main head. The last column also returns some of the **original** high-frequency residual in low-contrast areas. The three processed branches use identical nearest-byte rounding. BKN and BKW used the unmodified ComfyUI PNG truncation. Compare **within** a group for the tiny residual values.

On the 1080-wide XB low-angle take, the mean absolute change in a 62 × 82 window around strands of hair at x=774, y=556 went from 9.42 to 3.26 levels with protection. In a separate 64 × 60 window on the street at x=918, y=598 it stayed 6.36 in both. Those crops were selected after inspection. Hair is still softer than in the input, and the measurements include background pixels.

In the six BKF close-ups the median width of the same distant edges was 4.60 with only distance, 4.60 with the hair option, and 4.62 with hair plus texture. Fine variation in low-contrast distant patches went from .69 in the originals to .28 after defocus, then .50 when some texture was returned. On the lighter BKD treatment it went from .69 to .42 to .57. All twelve measured eye strips matched the input with hair protection enabled. Wider views, reflections, crowds, stray glasses and missed hair remain risks. The [graph](alex-focus.json) leaves the amount at zero until the user chooses it.

Five submissions through the actual browser matched the reference PNGs pixel for pixel, including a zero control and the bundled sample. Both images sent to the slider also matched. A second checkout used the [installer](setup_focus.py) with local pinned files and plugin archive. A new slider submission and a plain graph without the slider each reproduced the expected result there. These are replay checks on the same machine and runtime.

### How much expression can the editor read automatically?

QA asked Krea's own BF16 Qwen encoder ten questions about each of 18 generated examples. [Reference labels](cue_trial.py) were recorded before any answers. Each query saw the same picture independently, without a text history. Three of the four eyes-squeezed examples are variants of a single kitchen view. Results describe these cases only.

| Detail | Full photo | Head crop | Main warning |
|---|---:|---:|---|
| Teeth visible | 18/18 | 18/18 | Only 5 positive examples. A few teeth can be visible even when a laugh becomes a small smile. |
| Lids open, squeezed, or hidden | 16/17 | 15/17 | All mistakes were sunglasses called open eyes. Omitted one uncertain label. |
| Nose direction in the displayed frame | 9/18 | 14/18 | Seven full-frame answers reversed left to right. Both views got all five frontal examples right. |
| Camera below the chin | 4/7 | — | Missed 3 of 4 low views. Eleven other examples lacked a confident label. |
| A phone inside the picture | 18/18 | — | Only 1 positive example. |

Two short caption requests per picture complete the 180 queries. In the over-the-shoulder example the model described a hand on a tray even though the hand is outside the picture. In one laughing frame the crop caption said the mouth was closed while the explicit question correctly identified teeth. In the plaza and beach examples the captions mention sunglasses but the crop question describes the eyes as open.

**Decision.** Keep automatic camera direction and hand contact out of the default prompt. Test narrowly worded cues with separate checks for obstructed eyes and an explicit override. A dedicated question can catch a visible fact without preserving it through generation. The [Japanese smile test](https://note.com/ai_portrait_lab/n/nb45ff4b9fc78) and the [four-model expression thread](https://www.reddit.com/r/StableDiffusion/comments/1ug5d91/flux2_zimage_krea2_ideogram4_face_expressions/) also use materially different targets. We still need a held-out test on a range of expressions.

### What was in the Alex training data?

The 30 image and caption pairs match the saved training manifest. All are 1024 × 1024. The captions describe ten close-ups, seven head-and-shoulders shots, three chest-up shots, eight waist-up shots and two full-body views. Three out of four detected faces span at least 27.6% of the image width. The median is 30.1%. The two full-body cases are 8.2% and 13.2%. A distant subject on a staircase therefore tests a relatively rare example in this dataset.

The [face contrast check](README.md#separate-tonal-range-visible-skin-detail-and-eye-contrast) illustrates a trap. On full-body shots, median fine skin contrast on the standard grid was .030 against .054 on the close-ups. The inner native-resolution reading reversed the order at .099 against .063. Both parsers gave similar results. Each native pixel covers more facial area in distant shots, which makes these measurements sensitive to features, shadow edges and scale. Do not conclude that any particular amount of skin texture proves a more photographic render. This audit alone does not establish a training defect.

### A change in the caption can remove the glasses

TB exercises the [New Take](new-take.json) browser export. There are four scenes, three from photographs and a bakery fallback without a photograph or typed request. Each has a first render alone, a local Klein edit and the same edit followed by Z. All 12 ran in the capped process. The three first renders per scene matched pixel for pixel. So did the Klein stage in both finishes. The eight saved composites left 93.5% to 98.2% of the scene outside the edit, with zero changed pixels there. The native canvas is 1088 × 1360. All posting copies are 1080 × 1350.

The beach and plaza women wore sunglasses, the woman at the bakery wore clear glasses, and the woman on the stairs wore neither. The automatic identity captions missed all three pairs. All six edits of those three scenes lost the glasses. There was another change across runtimes. In the previous uncapped TA beach run, the same source and scene text produced a slightly different first render. The mean absolute channel difference was 2.28 levels. The original follow-up caption had named the sunglasses. Use the same stored first render to isolate what the wording actually changes.

In TX, [one extra sentence](visible_details.py) told Klein to keep the dark sunglasses over both eyes. Each row pair reused the same generated scene, seed, portrait and edit graph. On seed 27012026 the control reproduced both TB edits pixel for pixel, including mask and posting copy.

| Three finish seeds per first render | Generic accessory sentence alone | Extra sentence naming sunglasses |
|---|---:|---:|
| Beach, sunglasses present | 0/3 | 3/3 |
| Plaza, sunglasses present | 0/3 | 3/3 |

Both [parsers](eyewear.py) and visual review agreed for all 12 finals. The dark frames vary in shape. The edit still turns the head toward the camera on the plaza. One [independent Klein report](https://www.reddit.com/r/FluxAI/comments/1t0j9cw/flux2_klein_image_consistency_and_image_editing/) also describes a successful glasses transfer and trouble moving multiple accessories. It used a different procedure. The TX pairs share just two first renders. On the beach, she also loses some of her smile and the hair tie.

### Can a separate visual question recover the detail?

TQ asks five questions of the same Krea text encoder. A single prominent head could be isolated in 13 of 15 generated scenes. The other two scenes show two comparable subjects, one doubled woman in J3 and two different people by the bus. They were set aside before answering. The 13 include multiple seeds of the same locations. A visual check gives seven dark pairs, one clear pair and five uncovered faces.

| Reading method | Named the glasses in the eight applicable scenes | Remaining five scenes |
|---|---:|---|
| Automatic general outfit caption | 4/8 | No eyewear terms |
| Start with eyewear, then head angle and clothes | 8/8 | All explicitly denied eyewear |
| Whole frame, one classification question | 8/8, right kind | 5/5 none |
| Head region only, same question | 8/8, right kind | 5/5 none |

The simpler whole-frame question was sufficient on this set. A phrase denying eyewear is risky as an editing instruction since even mentioning it can add a pair. The control should omit that term completely on uncovered faces. Inspect the generated scene that is about to be edited so a requested removal in the first pass does not get reversed. Correct classification and correct editing are separate tests. In [work on captions](https://aclanthology.org/2024.emnlp-main.159/) the authors also distinguish open descriptions from question answering.

### Hands, objects and the rest of the picture

AW used plain Krea Turbo, 8 Euler steps and the simple schedule at 1088 × 1360. There are three scenes crossed with the same three seeds. In each pair, the only change in the API graph is a sentence in the positive text. The labels below record a visual inspection of the full pictures and crops. These are text-only tests of a possible first take before adding Alex.

| What the photo should show | Name the objects | Describe the action |
|---|---|---|
| A hand lowering one pear through the bag opening | No clear example in three | Two misses and one ambiguous overlap. Two fruit visible in the third image |
| A stream from the kettle spout to the mug | None of three | None of three |
| Hand on a silver handle with the door ajar | Three visible grips, first opening angle unclear | Three visible grips on open doors |

The kitchen determines whether the edit follows an event instead of merely rearranging objects. All three action images moved the spout over the mug and changed the direction of the kettle. Even at full size there was no continuous water column. The woman in the first control looked into the camera. The three action images all showed her looking down. In the shop the first control put a pear in each hand and the second added a phone. Every bakery photo appears to be taken from inside. The action images look like someone coming in or standing on the threshold, despite asking for a person on the way out. The grip and door check did not establish travel direction.

These are correlated attempts at just three events. They motivate [another prompt comparison](recipes.py) using the position of one object relative to another. See the [contact checklist](https://ai.aivip100.com/guide-ai-hand-object-contact-image.html). Inspect the file pairs in `AW-shop.jpg`, `AW-bakery.jpg` and `AW-kitchen.jpg`, each with a separate `-detail.jpg` sheet in the local study folder.

### Three new scene references

The holdout contains a sunset beach, a seat beside red leaves, and an indoor sofa. None of these three photographs was used to choose the four- and five-step timings in J2. Each contributed four trials at seed 27012026. WJ used a written description or a blank request with automatic descriptions. Both approaches used the scene for the first four or five of eight Krea steps, followed by plain text. Klein then edited that **new scene**, using the same front portrait of Alex. Z-Image Turbo at .33 was tried separately. All 84 files and the 12 graphs passed the integrity checks.

| Scene | Written | Automatic |
|---|---|---|
| Sunset | Both timings put a second woman in the same outfit on the left. She appears before Alex. | Both timings preserved the empty beach. Both lost the gentle smile at the Klein step. |
| Red leaves | Her head still points toward the same side. The cheek and hair pick up conspicuous red. | In one of the two edits she turns to face the opposite direction. |
| Sofa | Closed eyes and arm positions survive. Stronger eyelashes and a bright patch on the forehead stand out. | The eyes stay down. The head angle moves and the hair shifts away from her cheek. |

The first sunset captions mention a smile. Both follow-up captions describe the clothes and turn and omit the smile. The measured mouth-corner coefficient falls from .437 to .003 after Klein for four steps and from .539 to .002 for five. The Z finish changes those to .005 and .002 at posting size. The written versions are unsuitable controls for this question because the people in the first frame changed. The bright red and added people are observations. Their causes need one-change comparisons.

On red leaves with five automatic steps the second caption describes a slight right turn. The fitted horizontal turn moves from −14.7° to +25.6° before the Z pass. The difference in 3D orientation is about 45° with less than 1° spread from changing crop margins within each measurement. The error resembles the earlier bakery reversal in TH. On the sofa both written versions stay within 2° on the horizontal turn. Neither result measures the direction of the eyes.

One [Klein workflow discussion](https://www.reddit.com/r/comfyui/comments/1rcemhe/best_faceswap_with_flux2klein9b_and_face_enhance/) raised the same issue with head direction and expression. A [Qwen detailer](https://github.com/ping1979ping/comfyui-FVMtools/blob/main/nodes/utils/qwen_ref.py) reports that naming the mouth action helped one laughing example. Its [automatic rule](https://github.com/ping1979ping/comfyui-FVMtools/blob/main/nodes/qwen_ref_detailer.py) can skip a closed smile when the portrait also has closed lips. This is worth testing against the neutral portrait, including subtle smiles and non-smiling controls. [Retinex-guided relighting](https://library.imaging.org/admin/apis/public/api/ist/website/downloadArticle/ei/38/4/MWSF-31) reports a loss of identity retrieval even as colour and other metrics improved for its combined pipeline. The comparison uses a different model and intervention.

The pilot WH resolved a lazy switch twice with ComfyUI caching disabled. We recorded two complete series of model loads. WJ fixed the links to the selected branches for the trial. It still runs both parts of the eight-step Krea sampler, and logs one Klein edit and one Z pass per case. Execution took 106–134 seconds each locally, plus cooling time. WH took about 242 seconds, but the wording also changed, so this is not a controlled speed ratio.

### Head direction measurement

As a second estimate, [direction.py](direction.py) projects the nose onto an eye-to-mouth axis in the generated image. Across 137 distinct scene files from the initial set, the two techniques returned usable measurements for 116. The strict thresholds kept 48, of which 39 pointed left and nine right. All 48 agreed with the other method on side and 44 had absolute yaw above 15°. Those thresholds were selected while looking at the same set. They declined 89 out of 137. Agreement is not ground truth. An excluded profile from P even had the opposite sign in its fitted 3D estimate on visual inspection.

The [What'sUp benchmark](https://aclanthology.org/2023.emnlp-main.568/) isolates spatial relationships. [Newer work](https://arxiv.org/abs/2611.14060) tests sensitivity to left and right in visual tokens, including Qwen3-VL. Neither measures this local head edit. The useful question here is whether supplying the extra cue actually helps the final frame on a fixed first take.

[Motion](motion.py) estimates rotation differences from three crop margins with [Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) on generated scenes and edits. The transform belongs to the crop. Read the angles as approximations and keep the three-crop spread visible. The model's [limitations](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Blendshape%20V2.pdf) include low resolution, partial faces, extreme turns and lighting. Mouth coefficients are imperfect measures of visible movement. They say nothing about the subject's feelings. Eye direction under dark lenses remains unknown.

Across all six plaza finishes in TX, the fitted orientation changed by 20.3–26.4 degrees. The largest change from varying crop margin on any of those six outputs was 3.3 degrees. On the beach, all six differences were smaller, 4.8–8.9 degrees. In TP, keep the same generated plaza frame. Compare the frontal Alex portrait with two angled views. Cross the instructions naming glasses with instructions naming a downward head angle, and try a separate caption of the head. Front and glasses alone already exist in TX. This gives three paired seeds per recipe. An angled portrait changes its lighting and expression as well as its yaw.

### The face turned back toward the camera

TP and TX use **one fixed generated plaza frame**, three seeds for Klein and the same full-scene editor and mask. The short wardrobe description is fixed. Each cell below is the median change in fitted head orientation from the first take, in degrees. Smaller changes preserve the original angle more closely.

| What the final instruction described | Front Alex | Three-quarter Alex | Profile Alex |
|---|---:|---:|---:|
| Dark sunglasses, no direction | 23.86 | 19.73 | 17.81 |
| Round dark sunglasses, lowered chin, nose pointing down toward the left edge | 8.56 | 6.21 | 6.12 |
| Separate automatic head description | 11.31 | — | — |

Every paired comparison favoured the concrete direction wording over the eyewear sentence alone. Shape, gaze and length also changed with that wording. The automatic caption mentioned a slight downward angle and looking away but did not say left. In these three automatic cases the median fitted turn was −28° compared with −33° before editing. The downwards tilt was 2° compared with 11° in the first take. This helps explain why the result still looks somewhat upright.

All 21 edits kept eyewear by visual review and both parsers. The frames often became larger and more angular with the vague instruction. Eyes behind the lenses remain unobservable. Most small smiles disappeared. The first take had a mouth-corner coefficient of .207 with a spread of .109 across crops. The recipe medians were .000–.033. A person's expression needs its own review.

The six-view Alex comparison for the direction instruction was .530 for frontal, .414 for three-quarter and .438 for profile. Different angles, light and eyewear affect that diagnostic. The 0.09° difference between the two side views is below even the crop sensitivity. Nothing here justifies always switching to the side view. All 18 new TP edits completed under the memory cap.

### Testing automatic eyewear in the actual graph

[New Take Details](new-take-details.json) loaded in the local 0.43.0 frontend with 74 nodes. The four saved API exports covered three chosen images with blank requests and one prompt-only bakery fallback. TH ran three finishes on each. All 12 completed and retained identical first takes to TB. After composition, every pixel where the mask was zero still equalled the generated take. This includes the hair boundary only where the mask is zero. It does not certify that the boundary looks right.

| First take | Check eyewear | Head and eyewear | Head and eyewear plus Z |
|---|---:|---:|---:|
| Beach | 4.84° | 4.02° | 0.84° |
| Plaza | 25.38° | 12.97° | 10.58° |
| Stairs | 2.09° | 3.48° | 4.07° |
| Bakery | 20.76° | **49.50°** | **48.33°** |

These are estimated head orientation changes. The first column replicated the TX beach and plaza edits exactly. The second replicated TP's automatic head caption on the plaza exactly. Both accessory parsers and visual inspection agreed on presence of glasses for all 12 outputs. The two outdoor scenes kept dark glasses, the bakery kept clear frames and the stairwell acquired no glasses. Frame shapes and expressions still varied.

The bakery illustrates a failure that the accessory check missed. The outfit caption said right and the head caption described an unspecified side. The face went from a roughly −26° turn to +23° with the longer text. The uncomposited edit already has the wrong direction. Keep **check eyewear** as the starting point for this graph. An optional geometry check should be tested on both positive and negative turns and on nearly frontal faces. The four first takes were known from earlier tests, with only one finishing seed per mode.

### Can two extra words bring back the glasses?

Yes, on these plaza renders. Both first frames showed sunglasses. The camera description mentioned them on the five-step frame and omitted them after changing the people on the bridge. The second Alex edit lost them. Fixing the whole instruction kept the glasses in both versions, but that still left several possible causes.

[MGL](crowd_eyewear.py) crossed each first render with both automatic descriptions and both Klein seeds. In each pair the sole difference was the phrase **and sunglasses**. The first identity seed was 27012026. The second was 13042024. Both first renders came from the same reference, with the same Krea seed. Z stayed at 27012026. All 18 saved images from the two control runs, masks included, matched the originals pixel for pixel.

| Description | Without the phrase, first seed | Without, second seed | With the phrase, both seeds |
|---|---:|---:|---:|
| Beige bag | 0/2 | 0/2 | 4/4 |
| Handbag and watch | 0/2 | 2/2 | 4/4 |

Both glasses parsers and visual inspection agreed at the end. Both parsers already showed this pattern straight after Klein. The request to keep the sunglasses rescued six of eight paired edits. The other two already had them. Frames turned pale at the first seed and dark at the second. **Presence is much easier to hold than frame style.** These eight pairs tell us about the two descriptions in this plaza. The number of independent locations is one.

For a manual check, start with the visible clothing description and add a short phrase about the missing accessory. In Alex Light, typing into **Keep these details** replaces the automatic notes. If the scene already removed the glasses as requested, leave the phrase out.

### One direction cue on three generated scenes

TG changed one sentence specifying the side of the picture her nose points toward. The negative prompt, first image, identity portrait, clothing sentence and edit seed were fixed within each pair. The two left-facing cases are TB bakery and plaza, the right-facing one is L bus. These heads were selected because the geometric test accepted their directions. All three are clothed scenes generated from scratch or from scene cues.

| Median over three edit seeds per scene | No direction cue | Added direction cue |
|---|---:|---:|
| Bakery rotation change | 12.08° | 10.04° |
| Plaza rotation change | 25.46° | 14.03° |
| Bus rotation change | 10.39° | 7.50° |
| Absolute horizontal turn difference across nine | 13.77° | 5.58° |
| Absolute difference in mouth-corner coefficient across nine | .086 | .204 |

Estimated rotation drift decreased in all nine pairs, including the opposite turn on the bus. The smallest change was only 1.59°. Some small changes can be comparable to measurement uncertainty. The mouth-corner measure improved in just one pair. Visually the bakery woman's lips closed in all six edits. On the bus, two results turned away from the original gaze at the camera. The plaza chin stayed too high and the tied-back hair came loose. The glasses stayed visible on all 12 applicable edits, with changes to frame colour and reflections. No generated pixel outside each saved head mask changed. Compare `TG-bus.jpg`, `TG-plaza.jpg` and `TG-bakery.jpg` or their `-full.jpg` sheets.

The measured change comes from the added sentence on the three fixed first pictures. The short description of the outfit was written by hand. This does not establish that an automatic caption will choose the same words or that every shot should use a side cue.

#### Can a mouth cue recover the expression?

TN used those same three first frames and three edit seeds. First we added a short description of the visible mouth, including whether the lips parted and whether teeth were visible. Then we kept that text and switched from the neutral portrait to a smiling portrait. That last comparison changes **the whole portrait**, including its lighting and angle. We cannot isolate its smile.

| Median absolute mouth-corner difference | Direction alone (TG) | Mouth description too | Plus smiling portrait |
|---|---:|---:|---:|
| Bakery | .233 | .020 | .556 |
| Plaza | .206 | .206 | .182 |
| Bus | .074 | .092 | .101 |
| Across nine | .204 | .139 | .188 |
| Absolute horizontal turn difference across nine | 5.58° | 7.04° | 8.49° |

The mouth cue improved the mouth-corner score in just four of nine pairs. The median of the **paired changes** was within .001 of zero. The apparent benefit from comparing column medians depends heavily on the bakery. Switching portraits helped four of nine pairs. The two measurements use different scales. Neither measures whether a smile looks spontaneous.

At the bakery the slight opening of the mouth returned with the neutral portrait. Substituting the smiling portrait revealed teeth in all three. Two of three bus edits with the direction cue lost the glance back at the camera. The plaza expression changed little. All 12 applicable TN edits retained glasses. No stored pixel changed outside each head mask in all 18 edits. See `TN-bakery.jpg`, `TN-bus.jpg` and `TN-plaza.jpg` in the local study folder. Keep the expression instruction optional.

#### Does weighting the portrait help?

OA tested the same bakery, plaza and bus first takes, one edit seed per place. The normal four-step Klein edit exactly replayed TG's direction-only edit on all three. We ran a second control with a zero attention bias because this changes the attention kernel. That alone shifted average channel values in the head area by .46–.85 levels in absolute terms. All comparisons below use that second control.

| Portrait-key odds in the latter 16 blocks | Bakery rotation drift | Plaza drift | Bus drift | Bus mouth opening error |
|---|---:|---:|---:|---:|
| Unchanged | 7.29° | 13.21° | 7.37° | .358 |
| Doubled, all four steps | 6.51° | 13.13° | 7.50° | .275 |
| Doubled, first step | 6.84° | 12.74° | 6.73° | .220 |
| Doubled, final three | 7.19° | 13.77° | 7.54° | .355 |
| Halved, first step | 7.31° | 13.71° | 6.87° | .365 |

Doubling the odds throughout moved the held-out portrait similarity by +.014, +.024 and +.002. These are small changes and include sensitivity to angle and glasses. In the corresponding raw edits, mean absolute differences inside the control's head area were 5.24, 5.48 and 6.28 levels. Here the head area means the control mask above half opacity, sampled on the raw edit grid. Outside the saved output mask, all 18 final images kept the first frame's pixels exactly.

The largest angle gain from doubling on the first step was .64°. The mouth was still closed at the bakery. The bus subject kept looking away and laughing with her mouth open. At the plaza she held her chin too high. All the glasses stayed on. The follow-up should test the first-step signal on more seeds before treating these differences as useful. See `OA-bakery.jpg`, `OA-plaza.jpg` and `OA-bus.jpg`.

This is a low-memory experiment inspired by [RefGAP](https://arxiv.org/abs/2609.35708). It applies a fixed multiplier to the portrait's attention odds for every query. RefGAP measures attention mass and adjusts specific regions. Its paper's performance does not transfer to this test.

### Three portraits and two photographic adapters

The Omni node reported one 768 × 768 portrait or three 624 × 624 portraits per 1024 × 1280 scene. OM used manual grid placement, FP8 Krea 2 Turbo and eight Euler steps at CFG 1.0. These are the medians against the same six held-out synthetic views per generated subject. Higher scores indicate resemblance under this measurement. They cannot establish photographic realism.

| Scene | One | Three | Three, cropped | Three with Realism | Three with both | One with both |
|---|---:|---:|---:|---:|---:|---:|
| Beach | .618 | .671 | .629 | .682 | .658 | .593 |
| Plaza | .417 | .471 | .420 | .501 | .479 | .394 |
| Stairs | .545 | .602 | .581 | .558 | .574 | .532 |

Using three portraits increased the number in all three pairs without the photographic adapters. The per-view framing and pixel budget also changed. The beach scene lost the sunglasses in all six edits. Five plaza edits kept them. With three portraits plus both photo adapters, the head turned toward the camera and the glasses vanished. The same adapters with a single portrait kept them. All six stair edits avoided adding eyewear. The checks cover just one base image per scene and a single finish seed. Manual review agreed with the two accessory parsers on all 18 cases. The portrait comparisons can favour exposed eyes and forward-facing heads.

The first take still matters. For instance, the darker stair treads and the hand placement were already visible in the generated scene. Side areas changed further after Omni. This is a whole-image edit. The J5 masked alternative preserves the remaining pixels of that take, but can retain existing defects as well.

The staircase comparison in review 20 showed the initial photo, the generated four-step reference take and two finishes of that take. The reviewer preferred JA with the short instruction and Z at .33 over the three-portrait Omni result. The latter also changes texture in the dark wall. This compares whole workflows. It cannot isolate the effect of the portrait count, the model or the local compositing.

## Interpreting the human comparisons

The local [background detail review](context_review.py) isolates a narrower question. Can you distinguish a single detail from a generated scene and one from a phone? It mixes 16 details from each source, all at the same display size. A first choice precedes the optional explanation. In [experiments on altered photos](https://link.springer.com/article/10.1186/s41235-017-0067-2), people who spotted an edit often had difficulty locating it. [Experiments with earlier image models](https://pmc.ncbi.nlm.nih.gov/articles/PMC3554546/) found that observers could learn to tell small patches apart. The review therefore provides no feedback between trials and reports familiar details separately. The [crop choices](context_views.json) are deliberately selective and the public originals have different processing histories. No full photo or identity judgment follows from this exercise.

Two studies make it useful to ask different questions. [Huang and colleagues](https://doi.org/10.1109/ACCESS.2025.3626978) report that expression, facial proportions and skin texture tracked authenticity ratings for generated portraits. The 508 survey respondents saw a limited range of portrait types. Treat those cues as prompts for inspection. In a separate [filter preference experiment](https://www.sciencedirect.com/science/article/pii/S0141938226004130), the unfiltered version ranked first for generated pictures and Clarendon ranked first for real ones. Each test had 21 participants and the generated pictures used PixArt-Sigma. This is a reason to keep the untreated comparison. A preferred filter gives no evidence that viewers will classify an Alex picture as a real photograph.

We have **preferences among generated pictures**. We have no measured real-photo recognition rate for Alex. First impressions, a choice between two variants, confidence in the person's identity and a defect noticed while zooming are different observations.

Three precautions for a future mixed set follow from the evidence. Save an initial response without coaching, since [four experiments with StyleGAN2 faces](https://www.sciencedirect.com/science/article/pii/S0747563226001901) found that training changed subsequent classification. Keep familiarity separate from photo realism, as in [two recognition experiments](https://onlinelibrary.wiley.com/doi/pdfdirect/10.1002/acp.70278). Record real photographs mistaken for generated ones as well as the opposite error. [Moshel and colleagues](https://amandakrobinson.github.io/pdfs/moshel_fake_faces_VisRes2022.pdf) describe why averaging across both can be misleading. A set where every generated photo features Alex and no real photo does would also leak the answer through identity.

* [Kamali et al., sections 5.5 and 5.8](https://arxiv.org/abs/2502.11989) found that responses to synthetic images changed with randomized display duration. Accuracy rose from about 72% at one second to 82% at twenty. In their regeneration comparison, the selected image received the more photographic response in 408 of 482 same-prompt comparisons. They used earlier generators. Keep every seed available, especially alongside personal selections.
* [An online feed experiment](https://arxiv.org/abs/2403.16760) used self-paced scrolling and multiple media types. [An eye-tracking study](https://www.mdpi.com/1995-8692/18/6/61) asked people for their reasons on a second viewing of a small mixed set. A quick reaction to the complete picture and a later check of hands or menu lettering can reasonably disagree.
* [A 27-system preprint](https://arxiv.org/abs/2610.22553) found idealisation even for neutral occupation prompts. It includes Klein and omits Krea. The images were requested facing the camera. The study measures perceived attractiveness, so a change in those scores would not establish better photographic realism.
* [A 47-attribute verification audit](https://arxiv.org/abs/2103.01592) found effects of eyewear and expression on two other recognition models. [FaceCrafter's Table 1](https://arxiv.org/abs/2505.15313) shows expression control and similarity scores moving in different directions. [DiffPortrait3D's Figure 15](https://arxiv.org/abs/2312.13016) shows missing accessories and errors in newly exposed regions. These are reasons to inspect our shots individually. None predicts the numerical outcome of our ReID tests.

The reviewer preferred the Klein finish in two early pairs. In the first pair, the finish, grade and visibility of the eyes differed together. In the other, the reviewer pointed to lighting and an overly centered face. The matched beach and plaza comparisons subsequently favored the 0.33 Z-Image final pass, with the presentation order reversed. The second vote is inferred from the reply referring to the first image as more plastic. These are informal preferences from one viewer on a phone. They do not measure fooling a panel of independent observers.

The staircase exposes a possible cost. At 0.33 the median similarity to six additional synthetic portraits moved from 0.593 to 0.417. At 0.15 it was 0.550. For the other two scenes the score was similar or slightly higher at 0.33. The metric is a warning to inspect the small, brightly lit stair face, with no universal threshold. The six other portraits have no exact-file overlap with the training set but share a synthetic origin. Eyewear and angle affect face embeddings. The identity model's own training portraits would be an even weaker independent check.

The reviewer declined both staircase treatments, citing mismatched face lighting in each and a different face at 0.33. On the first seed, the median cheek lightness in a fixed region was 60.6 on the saved first scene, 87.6 after Klein, 85.7 after 0.15 and 82.0 after 0.33. The exposed shoulder also changed by about 21 points after Klein, and the hand by 9.3. The four regions were checked visually across these frames. A hair strand crosses the last shoulder patch. This illustrates why trying to remove the problem only at the end could miss the larger shift upstream.

The reviewer also said the outputs felt too much like face substitutions on the source. Identity evaluations deliberately reused one generated picture. This is a separate issue from whether that picture was sufficiently distinct from the original. Compare the original with the first stage before evaluating Alex.

### Testing the flash instruction separately

I kept one generated stair scene, one cropped portrait, and the same pose and clothing instructions. The table shows median cheek lightness L* on a 0–100 scale. The first render measured 60.6. Each row uses a different seed for the four-step Klein edit. The six other variants in this batch tested a short instruction and a description of ambient light.

| Finish seed | Flash and window | Flash alone | Window alone | Neither clause |
|---|---:|---:|---:|---:|
| 27012026 | 86.6 | 94.7 | 66.1 | 69.4 |
| 13042024 | 71.3 | 69.7 | 65.6 | 69.6 |
| 31102025 | 74.3 | 79.0 | 64.1 | 68.1 |

With the flash clause the first seed produced a very bright face. The other seeds produced bright flares at the hairline, including a streak in front of one eye. None of the six window-only or neither frames showed those flares. The second row's cheek reading alone would have missed the problem. Some shoulder samples landed on sleeves, so the shoulder comparison is excluded here. The window-only version stayed closer to the first render's cheek lightness in all three pairs compared with neither clause, but still added a bright rim to the hair. These results concern one picture. Use a short identity edit with the already established light as a starting point.

### Colour consistency on the distilled editor

IC used the [April 2026 LCS adapter](https://www.reddit.com/r/StableDiffusion/comments/1sojzpl/flux2_klein_9b_lcs_consistency_lora_20260415/) with the four-step distilled Klein 9B checkpoint. Its author trained it on Base. This is a compatibility check on a different checkpoint. It crosses three strengths and two versions of the same identity instruction on the saved beach, stair and plaza scenes. Each location has one seed. The longer prompt adds the final sentence about the existing light.

| What changed | 0 | 0.5 | 1.0 |
|---|---:|---:|---:|
| Stairs, cheek L*, flash and window | 86.6 | 70.5 | 64.2 |
| Stairs, cheek L*, short | 69.4 | 65.2 | 62.3 |
| Stairs, similarity to six reserve portraits, short | .597 | .562 | .509 |
| Plaza, shirt b*, noon sentence | +9.2 | +7.7 | +5.8 |
| Plaza, shirt b*, short | +5.5 | +4.6 | +4.7 |
| Plaza, sky b*, short | −29.5 | −28.5 | −27.9 |
| Plaza, similarity to six reserve portraits, short | .462 | .468 | .390 |
| Beach, similarity to six reserve portraits, short | .479 | .477 | .429 |

The original stair render's cheek was 60.6. On the first plaza render the white shirt measured +3.2 and the sky −30.1. Positive b* is yellower and negative b* bluer. At full strength the stair lighting was close, but the woman lifted her chin. In the plaza she turned further from the camera. The similarity diagnostic can be affected by those changes. The same-direction decline at full strength on all three short prompts deserves a repeat. On the plaza shadow the short-prompt peak slope remained 21.8–22.8 against 16.8 in the first render. Adjusting the adapter did not restore the background or its shadows.

### The backgrounds need different amounts of softness

The two sides of each 4∶5 image contain distant people, architecture, poles and railings. We measured the width of strong, isolated brightness transitions there at the same viewing size. Larger numbers mean a wider transition. The fixed measurement regions can also contain a nearer object or a shadow. These are general sharpness checks.

| Median side transition width in pixels | Reference crop | Original 017 first pass | J2 at five steps | TB first take |
|---|---:|---:|---:|---:|
| Beach | 2.75 | 3.37 | 2.66 | 2.66 |
| Plaza | 4.20 | 3.33 | 3.64 | 3.87 |
| Stairs | 2.08 | 3.47 | 1.63 | 1.48 |

Seed 27012026 throughout. The original plaza generation made the two sides quite different at 2.50 and 3.67 px. The input measured 4.20 on both sides. TB gave 3.87 and 3.86. At the stairs the reference itself measured 2.02 on the left and 4.79 on the right, with very different content. For this reason, avoid any rule to force both halves equally sharp. The older 017 recipe and the two newer recipes differ in several ways, including rendering size. This comparison cannot assign a cause to one setting.

As a check, Gaussian smoothing with standard deviations 0, .5, 1, 2, 3 and 5 px on each measured input increased the reported width in that order on all three. The two independent camera samples had median widths of 2.98 and 1.63. One of the 37 phone photos had insufficient edges. This variability is another reason to use the actual inspiration for comparison and avoid chasing a universal blur setting.

## What happened with MOSS

M tested a 896 × 1120 SFT model and the rank-64 edit LoRA. One seed per scene was used. The base picture, identity crop and basic instructions were those used for the Klein comparison. The input order was reversed in the third treatment with image labels adjusted. In all three plaza edits the raised hand dropped. In all three stair edits the face became very bright. Both daylight scenes kept a dark ponytail. Median face similarity against the reserve portraits stayed below 0.19 in all nine edits. Sunglasses, pose, highlights and small faces all affect this statistic. The independent kitchen test produced an image with window light and a laugh but an ambiguous grip on the cup. These checks cover one adapter, three sampled editing routes and a small canvas. They leave the base model and other adapters open.

## Does a change of position create a new setting?

In D, General Edit was active, with no style stacks. Euler, simple, eight steps, CFG 1, reference strength 2. Each location used one fixed seed. The numbers below show the horizontal motion in pixels of the largest group of matching edge tiles. A 640-pixel-wide analysis copy gives a quarter width of 160. The number in parentheses is the count of tiles in that group.

| Scene | Aligned | Balanced 75% | Beside |
|---|---|---|---|
| Beach | 0 (62) | +160 (39) | 2 matches in largest group |
| Stairs | +4 (58) | +160 (27) | 1 match |
| Plaza | 0 (96) | +168 (48) | 0 matches |

This agrees with a quarter-width positional shift. Parts of the old scene can follow that shift precisely. A smaller group of matches does not guarantee a better picture. The beside stairwell lost the expected stair layout. The direct beach shot changed some of the image while reproducing specific people. A separate within-image inspection caught the same cluster of people twice on the left of archived configuration 043, seed 13042024. Both defects are worth checking at full resolution.

The first J run used the same camera, subject description, green clothes and request for a second shot for three different positions. With seed 27012026, aligned weight 2 preserved even the screenshot arrow, with 85 of the 96 possible side tiles returning close to their original position. Beside produced two women in near-identical poses. The quarter shift placed the figure in two positions at different angles, keeping 47 matching tiles together at a horizontal displacement of 164. Only the beside pair triggered the updated gallery warning. Visual review remains necessary.

Separating the early and late sampling steps gave another control. Use the same eight-step Euler schedule and initial noise throughout. In the first part, include both grounded vision and the aligned reference with General Edit. In the second part use the original Turbo model and plain text with the remaining noise. In the beach trial, cutting over after steps 2, 4 and 6 gave 1, 1 and 13 direct tile matches, respectively. Using reference conditioning for all 8 gave 85. The dress neckline changed after 2. The hand, sunglasses and single subject survived after 4. After 6 some bystanders remained close to the same places. This varies several forms of conditioning together. It does not isolate a particular module. A control split between steps 4 and 5 without an input change was close to the continuous render, with an average absolute channel difference of 0.26 on an 8-bit scale. It was not pixel identical.

### Can we keep the pose and let the visitors change?

On the beach, look at the woman in a dark red dress with her back to the camera. The five-step version kept her by the man in white, along with a screenshot arrow at the right. When the [new trial](scene_release.py) stopped following the photo earlier in selected areas, a woman in a black top and denim appeared at the bar, the man changed position, and the arrow disappeared. The green dress, sunglasses and hand on hip stayed close. The roof edge and posts changed too.

The [Blended Latent Diffusion paper](https://cris.huji.ac.il/en/publications/blended-latent-diffusion-2/) motivated a test of local control. Here both branches generate a scene from the same noise with the same description. One follows the aligned photo for five steps. The other follows it for three, then uses text alone up to step five. A binary mask selects between the two unfinished states. The last three steps use text alone across the whole picture. Krea decodes the result once. There is no separate blend of finished photos, depth guidance or Alex edit.

MR used three photos, one seed and six branches per photo. The [checks](check_release.py) measure average absolute colour change from following the photo for five steps everywhere, on a scale of 0–255. For these measurements each 8 × 8 tile contributes one mean colour. Regions are fixed before rendering and omit ambiguous edges. They are boxes, so the numbers measure local change, not the identity of people.

| Where the photo stops guiding the picture after step three | Stairs subject / visitors | Plaza subject / visitors | Beach subject / visitors |
|---|---:|---:|---:|
| Everywhere, same extra sampling boundary | 17.1 / 34.0 | 23.4 / 30.0 | 20.2 / 31.6 |
| Everywhere except the subject plus a margin | 3.9 / 32.1 | 5.0 / 28.7 | 6.6 / 28.3 |
| Boxes over visitors and the screenshot arrow | 1.3 / 31.3 | 1.9 / 28.6 | 3.8 / 30.6 |

The smaller selection kept the foreground closest in these three trials. It also removed the upstairs visitor. The original stair railing already has two offset sections near her. MR introduces an additional break farther to the right, where the edge of the small selection meets the intact rail. Both versions that changed most of the surroundings put an extra woman directly above the subject's head. On the plaza bridge the crowd moved and a tiny face at the railing still looks questionable. Inspect small people, long straight lines and the space inside the elbow at full size.

One important control failed to reproduce exactly. Splitting the same three-step-guided path again at step five without changing the model or the conditioning moved native pixels by an average of 1.61, 6.61 and 4.42 levels on the stairs, plaza and beach. The table therefore uses the extra boundary on all branches in the comparison. The displayed versions are examples, not evidence that the underlying mask guarantees new people, continuity or an unchanged subject.

The [ComfyUI example](https://comfyanonymous.github.io/ComfyUI_examples/noisy_latent_composition/) gives a useful comparison. It joins partially rendered independent subjects and a background before a shared finish. [Bradbury and Zhong](https://openaccess.thecvf.com/content/CVPR2026/papers/Bradbury_Your_Latent_Mask_is_Wrong_Pixel-Equivalent_Latent_Compositing_for_Diffusion_CVPR_2026_paper.pdf) show why a mask in a compressed representation need not preserve its edges in the decoded picture. Their measured decoder was a Flux VAE. Here the Krea model uses a different VAE and three further sampling steps. We use both region measurements and visual checks.

### How much of the reference do we need for a simple colour change?

MI contains 18 Krea Turbo first renders. The [experiment](return_photo.py) adapts a [published study of switching conditioning](https://arxiv.org/abs/2610.01681) to eight steps, with fixed sampler boundaries. We changed both the source image conditioning and the General Edit adapter together. [The original examples](https://github.com/pbnc5r6/conditioning-switching/tree/main/examples) use different models and schedules. There was no Alex edit, Z finish, spatial shift or mask. Each scene has one seed. The request names only the change and asks to keep everything else. The description instead states the desired appearance in a longer account of the photograph.

| What the model receives | Beach dress | Stair dress | Plaza glasses | Raised hand |
|---|---|---|---|---|
| Request for all eight | Red | Blue | Removed | Visible |
| Description for all eight | Red | Blue | Remain | Visible |
| Description, photo for first five | Red | Blue | Remain | Visible |
| Description, skip photo on step 3 | Red | Blue | Remain | Visible |
| Request, description alone on step 3 | Red | Blue | Removed | Gone from view |
| Description, skip photo on steps 3–5 | Red | Blue | Removed | Visible, moved |

This dress check asks whether the garment changed colour. It doesn't count colour fidelity in dark folds or the integrity of each sleeve. The [clothing check](garment.py) found the requested channel dominant on at least 99% of the upper sample across the twelve dress edits. The lower stair sample includes black tights. On the beach, the long break also changed the neckline, the bar and the crowd. The close versions retained people and even small screenshot controls. Use the short edit as a starting point for changing one thing in a photo. Test a new scene separately. This trial differs from the original multi-pass graph in several ways, so it cannot identify the original point of failure.

Both glasses detectors agreed with the six plaza observations. Both pose estimators found **zero common wrists** for the request that switched on step 3. Their 90th percentile pose differences on the joints they could still see were only 1.17% and 1.10% of image width. The small error hides the failure. Inspect missing joints before reading any summary of the detected ones. That particular version changed both the source and the prompt on step 3. The [plaza follow-up](plaza_timing.py) holds each prompt fixed across timings.

### How can the same edit remove sunglasses and add a third arm?

[Plaza timing](plaza_timing.py) holds the wording constant across the four sampler calls in each run, with eight Euler steps total. The first instruction describes visible eyes looking down to the side and specifies the original outfit and raised hand. The second adds only “Remove only her sunglasses.” at the start. Both instructions use the same three seeds at each timing. These are first renders at 1024 × 1280, before introducing Alex. See the [verification code](check_plaza.py) and the **Removing glasses** chapter in the local tour.

| What the scene edit used | Visible eyes only, glasses off | Explicit removal, glasses off | Raised hand still on the same side after explicit removal |
|---|---:|---:|---:|
| Photo and edit model for all eight steps | 0/3 | 3/3 | 3/3 |
| Pause both for the third step only | 0/3 | 3/3 | 0/3 |
| Stop both after step five | 0/3 | 0/3 | 3/3 |

Seed 31102025 makes the problem obvious. Pausing for just step three puts two arms on the same side, one touching the railing and another raised. The opposite hand goes into a pocket. Both pose estimators report **one person with two wrists** even here. Across the three explicit requests with that pause, the largest visible wrist displacement per image is at least 21% of the image width by both estimators. With continuous editing the largest is below 2%. Check individual joints and the frame itself. A count of detected people and a small median movement can miss the failure.

Treat this as a test of the wording **and** schedule in one photo. Each switch changes the edit weights, aligned reference and image-conditioned instruction together. The [next test](late_paths.py) separates those paths in the last three steps. Keeping all eight guided is an experimental setting for small edits, outside the existing Take Two control range. It can also keep background faces that should change.

### Can I keep an edit after I let the photograph go?

Yes, in the plaza test. [MFX](late_paths.py) holds the same request, seed and first five steps constant within each row of comparisons. It changes three inputs to the last three steps. **Edit** keeps the General Edit V2 LoRA on Krea 2 Turbo. **Vision** lets the instruction encoder see the photograph. **Layout** supplies the aligned photo to the sampler. Every variant still receives the written request. See the [underlying implementation](https://github.com/lbouaraba/comfyui-krea2edit/blob/13ef60f20828949becada815d3cbc371eb5ccaab/__init__.py) and the **Last three steps** chapter.

| Last three steps | Glasses removed | Side patches that closely match the photo, by seed |
|---|---:|---|
| Plain text | 0/3 | 7, 7, 7 |
| Vision | 0/3 | 15, 9, 12 |
| Edit | 3/3 | 11, 5, 8 |
| Edit + vision | 3/3 | 12, 10, 13 |
| Edit + layout | 3/3 | 95, 95, 95 |
| Edit + vision + layout | 3/3 | 95, 95, 95 |

Seed order is 27012026, 31102025, 13042024. The [side check](scene_match.py) finds 93 to 95 textured patches per render and counts those with a strong edge match within four pixels on each axis. A tiled rail can match repeatedly. A change of viewpoint can lower the count. It cannot say whether a person's face was copied. The raised hand stayed on the correct side in all 18 renders. The largest estimated wrist shift was below 2% of the width in both pose checks.

This explains why the old switch was frustrating. Disabling the reference also disabled the edit LoRA. [Alex Shade](README.md#open-alex-shade) lets you keep the LoRA after releasing the photo. Try this for a small literal edit, and inspect jewellery, shoes, hands and bystanders. These trials test one request in one scene before the identity pass. The six repeats of the earlier all-on and all-off cases had the same glasses outcome, with mean absolute pixel differences of 0.21–1.60 on the 0–255 scale. None was an exact replay. The research runs also use more sampler boundaries than the production control.

### Do the changes stay near the selected visitors?

MX repeats the six layouts at seed 13042024. Both the seed and the opening of the last instruction changed from MR. This second trial tests whether the pattern holds in another condition. Compare variants within each trial.

| Region allowed to change two steps sooner | Stairs subject / visitors | Plaza subject / visitors | Beach subject / visitors |
|---|---:|---:|---:|
| Whole photo with the extra sampling boundary | 16.0 / 26.6 | 25.6 / 30.7 | 20.7 / 38.7 |
| Everywhere except the subject plus a margin | 2.7 / 25.5 | 4.4 / 26.9 | 5.7 / 35.9 |
| Selected visitors and the screenshot arrow | 1.2 / 25.1 | 2.1 / 24.3 | 4.7 / 37.5 |

Across MR and MX the small selection made less change to these subject regions in all six comparisons. The people at the bar visibly changed. With the new seed, the face detector's centre moved by at most two pixels per axis in all three pictures, relative to using the photo for five steps everywhere. This measures location only. The short top, purse strap and raised hand on the plaza looked closer to the five-step image than in the fully released branch. At the top of the stairs, MX generates what looks like a post between the offset rails. Three people appear on the lower landing even in the five-step control. The box on the upper visitor has no direct control over that part of the picture.

### Where did the group on the landing come from?

[MC](stair_people.py) crossed three seeds, two reference schedules and three sentences on the same staircase. Compare the last two columns to isolate the words “Other visitors stand in new positions.” Counts are a visual reading of the right landing. In each column the first count uses five steps of guidance everywhere. The second uses three around the upper visitor and the screenshot arrow, five elsewhere.

| Scene seed | A second photograph a moment later, with visitors | A moment later, with visitors | A moment later alone |
|---|---:|---:|---:|
| 27012026 | 0 / 0 | 0 / 0 | 0 / 0 |
| 13042024 | 3 / 3 | 3 / 3 | 0 / 0 |
| 31102025 | 0 / 0 | 0 / 0 | 0 / 0 |

The original has one visitor upstairs at the window. She remains visible in all nine full five-step runs. Releasing her area sooner leaves the window empty seven times. In the other two, seed 31102025 with the visitors sentence produces a distinct figure in the window, facing different ways depending on the opening phrase. In all nine early releases the screenshot arrow disappears. Some diagonal rail sections bend or separate. These counts describe three seeds of one scene. No face matching on visitors was used. Keep the extra sentence opt-in and mark the existing bystander only when needed.

The four repeated graphs have identical inputs, prompts, seeds and saved photo hashes. All four repeated the presence or absence of people on the landing and upstairs. **None repeated every pixel.** Mean absolute differences from MR and MX at native size were 0.60, 0.79, 0.67 and 0.96 levels per channel on the 0–255 scale. In 0.17–0.39% of pixels at least one channel changed by more than 32. The cause remains open. This limits conclusions from small local differences.

### Can a detector pick the areas for us?

I ran a [COCO instance segmenter](people_masks.py) on six existing scenes. It offers an initial selection, subject to important errors. Scanning the beach at several scales marked both people and portions of palm trunks. Requiring agreement with the crop interior for the extra passes reduced the medium selection from 3,894 to 3,051 of the 20,480 cells. On the bridge it still missed distant people. The upstairs visitor scored only .16 on the full crop and did not survive the threshold. In one close view of the leaves, the model scored a patch of foliage at .88. That patch was excluded by the .90 threshold for extra passes. The three single-subject controls ended with empty selections. These filters were chosen after looking at the same photographs. No estimate of accuracy on new photos is warranted.

Related work asks separately which objects draw attention and which the photographer intends to change. [Huynh and colleagues](https://arxiv.org/abs/2305.17624) use a click and context. [SADL](https://arxiv.org/abs/2606.30393) considers distractors relative to the intended subject. I would use the automatic result only as a preview. Both [structure-guided inpainting](https://arxiv.org/abs/2103.15087) and [a retouching demonstration](https://phlearn.com/tutorial/clean-up-photos-three-photoshop/) suggest checking the existing lines where edits start and stop. Neither tests our model.

### What the Alex edit did to a neighbour

MHR took the six generated MR scenes from the five-step and changed-visitor branches. Each went through Alex Light twice. One run used identical written instructions for both versions of each location. The other let the automatic description change. Both native composites and their posted versions passed the [pixel checks](check_crowd_finish.py) in all twelve cases. The new crowd on the beach was still there after both edits.

**A perfect check outside the mask can miss a bad mask.** In the five-step beach frame, the hair of the woman in black joined the subject's hair. The original mask included part of this neighbour. After Light with fixed instructions, 13,087 native pixels in the marked visitor area differed from the first render. The overlap went back to the segmentation of the first frame. The raw Alex edit alone contributed no pixels there before expanding the edge. For the other five generated frames, both native composites matched every pixel in the visitor boxes with both wordings.

The [MediaPipe categories](https://ai.google.dev/edge/mediapipe/solutions/vision/image_segmenter) include hair, face and clothing. Different people can have the same category. [Sun et al.](https://openaccess.thecvf.com/content/CVPR2022/papers/Sun_Human_Instance_Matting_via_Mutual_Guidance_and_Multi-Instance_Refinement_CVPR_2022_paper.pdf) discuss this problem on fine overlapping boundaries. [MaGGIe](https://openaccess.thecvf.com/content/CVPR2024/papers/Huynh_MaGGIe_Masked_Guided_Gradual_Human_Instance_Matting_CVPR_2024_paper.pdf) estimates a separate matte per person. Our [small experiment](../../custom_nodes/as_inf_hair_boundary) reuses the existing classifier. It starts at the centre of the detected face, follows confidence above .60 and allows another .08 face widths around that component. It does this separately for the original and the edit before combining their masks.

| Version | What it removes | Final images changed out of 30 |
|---|---|---:|
| Near | Everything outside that allowance | 29 |
| Guard | Only large unsupported side regions near head height | 3 |

All three Guard interventions were on **one underlying first render**. In the fixed description before Z, after Z, and with an automatic description after Z, the original edits changed 13,066, 13,087 and 13,089 pixels in the visitor boxes. Guard brought those counts to zero. The other 27 native images, masks and posts stayed pixel-identical. These are 30 input pairs with repeated scenes in five CPU batches. The 12 comparison pairs outside MHR cover the hat, red leaves, sofa, bakery, bus and plaza. The [checks](check_boundary.py) also reproduced all 30 originals. Counting an entire visitor rectangle also counts architecture and any subject hair in it. The numbers are a way to locate changes for inspection.

This is a candidate for crowded scenes. A wide, confident connection to the wrong head can still get through. A real lock of hair extending sideways at head height may get cut. The original Alex Light workflow stays available as the control.

### How much moved, and did the pose actually change?

On the original 017 plaza frame the woman moved right by about **26% of the width**. Once scale and position are accounted for, the median remaining joint movement was only 0.48% with the Full estimator and 0.60% with Heavy. The stairs moved right by about 24%, with 1.67% and 1.15% remaining. The beach was different. The centre of its visible joints moved right by about 7%, and neither estimator saw two wrists. Translating the reference grid can move an almost identical pose across the frame. The actual change depends on the photograph.

I compared 66 first passes in A, J2, J3, JD and TB to the corresponding A crop using [two MediaPipe pose models](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/python/vision/pose_landmarker.py). Both models rejected three duplicated plaza subjects in J3 and missed a clear single match for three beach results. They are related estimators. Agreement is only a sanity check. The numbers below are distances in the picture plane. They do not measure identity, camera realism or the shape of the fingers.

#### Rebuilding the room from depth

DP has 18 first passes at seed 27012026. [Patil's depth adapter](https://huggingface.co/Patil/Krea-2-depth-controlnet) saw a greyscale estimate from [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf). There was no colour image or Alex portrait in the generator. Each value is the median distance over visible body landmarks as a percentage of frame width, before adjusting position. Values are Full / Heavy. The last column uses the earlier joint image and word conditioning for five of eight steps and a longer prompt. It is a point of reference, outside the controlled sweep.

| Scene | Words | Depth 0.6 | Depth 1 | Depth 1.15 | J2 at five |
|---|---:|---:|---:|---:|---:|
| Beach | 17.2 / 13.6 | 15.7 / 14.6 | 3.2 / 1.2 | 2.5 / 1.2 | 1.6 / 0.7 |
| Plaza | 20.8 / 21.0 | 19.3 / 19.0 | 2.9 / 3.6 | 2.9 / 4.0 | 0.8 / 0.8 |
| Stairs | 14.9 / 19.7 | 19.1 / 15.2 | 2.6 / 1.7 | 1.3 / 1.2 | 0.6 / 0.6 |

Depth 1 restored the diagonal rail and bent knee. At 0.6 the lead leg and the whole figure moved. At 1.15 the stair pose was closer but the bright window, flash and distribution of gold discs still changed. On the beach the gathered sage dress became a darker flowing green one. The bar customers visibly changed, an advantage when a new group is wanted. On the plaza at 1 the one shared wrist moved 8.7% of the width by Full. At 1.15 the worse wrist moved **22%**, even though the median barely changed. Extra pose and light instructions at strength 1 left a 9.6% wrist error. The source's hand-to-rail relationship still needs inspection.

This agrees with [the reported limitation on hand poses](https://www.reddit.com/r/comfyui/comments/1v4a0w9/krea_2_depth_lora_first_impressions_how_to_get/) and [a separate observation about style](https://note.com/kongo_jun/n/nb6f047a529c9) on these three examples. Use depth as a lead when a new place and people matter more than clothing, light or wrist detail. Repeat on other shots before drawing a general conclusion. The gap between .6 and 1 is worth testing at intermediate values.

#### Can a photo work without an edit adapter?

I traced the [posted empty-prompt example](https://www.reddit.com/r/StableDiffusion/comments/1uvcmi9/how_good_krea_2_turbo_is_at_making_realistic/) to its [actual workflow](https://github.com/mholtgraewe/comfyui-workflows/blob/main/krea-2-ref2img.json). It sends the image into the language model and an encoded image into the sampler. VE isolates the first path, with an empty starting latent and standard FP8 Turbo. There are 18 first passes at 1088 × 1360. All use seed 27012026. The sixth treatment adds an aligned image patch and General Edit to the first five steps. No Alex portrait was involved.

| Median landmark travel, % of width, Full | Photo alone | Short request | Description | Description, photo for 5 steps | Plus aligned edit for 5 |
|---|---:|---:|---:|---:|---:|
| Beach | 10.8 | 12.4 | 13.0 | 11.6 | 1.4 |
| Plaza | 16.8 | 17.3 | 8.7 | 9.0 | 0.8 |
| Steps | 10.5 | 14.2 | 8.5 | 8.4 | 0.7 |

With the photo alone, sunglasses and the colours of all three outfits survived. On the beach the figure shrank to about 60% of the reference landmark scale. A short request brought the hand back to her hip at this seed. In the plaza it still left the ankles together and the raised hand down. On the stairs the view became frontal. The smaller 512-pixel version lost the upstairs person in red and replaced part of the hanging decorations with circles on a wall.

The short and empty arms use the native crop with a 1145-pixel limit. The longer descriptions share a different 768-pixel input. The large change from five to eight steps seen with aligned patches did not transfer to **visual conditioning alone**. With the same description, either duration gave a very similar camera position and pose. The two versions differ by 3.6 to 9.2 intensity levels on average, with about 1% to 7% of pixels changing more than 35 in some channel.

All 15 visual-only results had zero high-correlation side tiles in their original positions. The three aligned results had 7, 14 and 24 at the beach, plaza and stairs. Inspect bystanders directly. The aligned stairs added two figures to an empty landing on the right. Having no matches on this test cannot guarantee that nobody was reproduced.

This distinction between appearance and layout is consistent with an [independent conditioning study](https://github.com/fblissjr/krea-explorations/blob/main/docs/findings.md). The model knows many details about the scene without an aligned patch. It still needs a spatial constraint if the viewpoint and gesture matter.

#### Combining the photo with depth

This changed the tradeoff. DV has 18 first takes at 1088 × 1360. It uses the same cropped photograph, starting seed, sampling and short or empty text as the VE photo controls. Add one greyscale depth map as a separate input to the control adapter. The table shows median movement in percent of width with Full / Heavy. The hand cue adds a sentence at the same strength. No identity finish was active.

| Scene | Short request, no depth | Add depth 0.85 | Add depth 1 | At 1 plus hand cue | No request, depth 1 |
|---|---:|---:|---:|---:|---:|
| Beach | 12.4 / 13.6 | 2.5 / 1.6 | 2.7 / 1.7 | 2.8 / 0.9 | 3.2 / 1.2 |
| Plaza | 17.3 / 18.1 | 6.6 / 5.0 | 1.9 / 2.3 | 1.8 / 2.2 | 2.3 / 2.3 |
| Stairs | 14.2 / 15.5 | 3.6 / 2.7 | 1.4 / 1.1 | 1.5 / 1.0 | 1.5 / 0.7 |

At strength 1 with a short request there were 1, 0 and 0 matching side tiles in the original positions. Compare 7, 14 and 24 on the aligned edit above. That comparison also changes wording and the resolution supplied to the vision encoder. The beach patrons, lamp shapes and cables change visibly. The plaza tiles, canal and skyline are recognizable but some of the buildings change and the whites get brighter. The stairs gain an extra light above the woman. In the versions with depth, the green dress gets darker and the black sleeves come out shiny. The pose figures cannot detect those differences.

**The plaza hand exposes a limitation.** The short request at depth 1 leaves a hand in a pocket instead of near the shoulder. The two estimators measure 14.8% and 18.9% of width at that wrist despite a good median across the whole body. Describing the arm gets the wrist closer at 7.1% and 5.4%. It still misses the shoulder. At the beach we have only one wrist in common with the source in Full and neither in Heavy. Do not conclude that both hands match. A [separate discussion of the depth model](https://www.reddit.com/r/StableDiffusion/comments/1v4a1t8/krea_2_depth_lora_first_impressions_how_to_get/) also reports inconsistent limbs in Turbo and suggests ending the depth control early.

#### What if the depth signal stops early?

DT uses the same single seed as DV. In the first three columns Turbo runs eight Euler steps. The first column is a two plus six split with depth on throughout. The next two switch the depth adapter off for the last three or six steps while keeping the photo in the vision encoder. The last three columns use a separate ten-step schedule starting with RAW and ending with RAW plus the rank-256 Turbo adapter. These columns report the median Full displacement as a percentage of the frame width.

| Scene | All eight | First five | First two | RAW start without depth | RAW two with depth | RAW three with depth |
|---|---:|---:|---:|---:|---:|---:|
| Beach | 2.91 | 3.09 | 3.69 | 12.48 | 4.42 | 3.07 |
| Plaza | 2.27 | 2.02 | 3.41 | 7.33 | 4.74 | 2.54 |
| Stairs | 1.48 | 1.83 | 1.88 | 16.11 | 5.04 | 3.77 |

Two steps were sufficient for the approximate body outline here. At the plaza, the left wrist error fell from 15.1 to 6.5 but the right rose from 0.6 to 8.2, and she looked up and away. Five and eight kept her hand in a pocket. The beach median lightness went from 44.4 with eight to 51.0 with two, the dress getting noticeably lighter. The stairs median rose from 8.1 to 13.0. Neither number guarantees the right illumination on her face.

The [community suggestion](https://www.reddit.com/r/StableDiffusion/comments/1v4a1t8/krea_2_depth_lora_first_impressions_how_to_get/) to start with RAW did move the figure much closer to the right place compared with the RAW start alone. It also changed skin, fabrics and accessories. Check the right corner and rail on the three-step stairs result and the strap arrangement at the beach. The switch from two to three also changes the length of the RAW stage. It is not a pure depth comparison.

The split control was visually close to the uninterrupted DV scene. Its mean absolute RGB differences were 2.69, 2.78 and 1.56 levels out of 255 at the beach, plaza and stairs. Treat small shifts on this scale cautiously. The [depth workflow](new-take-depth.json) uses the single uninterrupted sampler for eight steps to preserve the original comparison.

#### Can we run it from the ComfyUI control panel?

DI uses [New Take with depth](new-take-depth.json) on the guarded desktop instance. The 76-node graph regenerated from the live schema was identical to the stored file. The browser exported all four inputs with valid crop values. The test runner checked those exports before changing the two toggles, instrumenting the outputs and running the resulting graphs. There were 12 successful runs and 83 intermediate or final files. Each row has **one seed**. The first three rows used a blank request with a reference. The fourth left both fields blank.

| Scene | Native frame outside the head edit, Alex / Alex with Z | Alex reference similarity, scene / Alex / Alex with Z |
|---|---:|---:|
| Beach | 94.0% / 95.2% | .288 / .520 / .250 |
| Plaza | 95.1% / 95.1% | .287 / .436 / .243 |
| Stairs | 96.9% / 96.8% | .284 / .662 / .428 |
| Bakery | 98.4% / 98.3% | .137 / .272 / .083 |

The [audit](check_take.py) reproduced all nine crops, depth maps and DV first takes at pixel precision. All four disabled native outputs matched their scenes. No pixel changed outside the saved edit masks on the eight edited native outputs. All 12 posting copies were byte-for-byte identical in decoded RGB to the Lanczos reduction from 1088 × 1360 to 1080 × 1350.

The right column is a similarity diagnostic against held-out synthetic views. The face in the bakery measured only about 63 pixels wide. Eyewear and angle affect these values. The texture pass changed the face noticeably, especially the lips at the beach and the eyes on the stairs. The glasses stayed visible at the beach, plaza and bakery and absent on the stairs. The shape of the frames changed. In the bakery picture her face turned about 21° toward the camera after the edit. The automatic description called both the beach and bakery expressions neutral. The slight smile at the stairs was correctly described but weakened in the direct Alex result. This leaves an expression problem even with a correct caption.

#### Does it follow a specific request?

DQ is a warning against making the DI result the default. In nine photo trials the actual text sent to Krea was checked. On the beach it asked for a deep red dress including the sleeves. At the plaza it asked for bare eyes and removal of the sunglasses. On the stairs it asked for a cobalt blue dress. Each had three versions, the request alone, the standard instruction plus request, and the same combination with depth released after five steps.

* **Beach** — All three first takes still had olive dresses. In both halves of the main garment, at most 0.3% of pixels met the diagnostic for a dominant red channel.
* **Plaza** — Sunglasses survived all three requests. In each case the caption on the new image told the identity pass to keep them. Both eyewear parsers and visual inspection agreed that the glasses were present before and after the edit.
* **Stairs** — All three turned just the upper part blue. The upper area scored 84–86% blue, the lower area 0%. At least 99% of each lower sample was dark. The change to blue is visible on the sleeves. A black skirt remains.

The standard brief asks for the clothes to stay the same. The same failures with the request alone show that wording is only one possible factor. The separate no-photo test requested a yellow sweater and pears in a grocery shop. Both appeared. The job folder still says bakery because that is the runner's name for the no-photo input. All ten ungraded posting copies passed the native protection and resize checks. These are three examples at one seed. Do not equate exact outside-mask protection with successful editing.

#### How much of the photo should the vision encoder see?

DR keeps depth 1 throughout, a short requested change, eight steps, Turbo, Euler, simple and the same seed. Each cap limits the longest side of the **vision input alone**. The output is always 1088 × 1360. The uncapped crops have heights 1130, 1190 and 1125 pixels respectively. The 1145 setting only reduces the plaza photo. Internally, the Qwen processor also rounds each side to a multiple of 32. In the last row the encoder sees only words, while the separate depth map still covers the full picture.

| Photo cap | Beach red, top / bottom % | Stairs blue, top / bottom % | Plaza |
|---|---:|---:|---|
| 1145 | 0 / 0.3 | 85.6 / 0 | Sunglasses |
| 768 | 0.7 / 0.4 | 86.6 / 0 | Sunglasses |
| 512 | 41.5 / 0.9 | 99.2 / 100 | Sunglasses |
| 256 | 98.7 / 100 | 98.9 / 96.7 | Sunglasses |
| 128 | 99.4 / 99.9 | 97.6 / 11.9 | Sunglasses |
| No photo in the encoder | 99.3 / 99.1 | 96.2 / 91.3 | Huge face merged with railing |

These are [fractions of sampled clothing pixels](garment.py) in a single frame per cell. Red or blue must exceed both other channels by 22 levels. They are **not** success rates. At 512 the beach dress has a red sleeve and an olive body. At 256 the fabric changes throughout but its neckline and length change too. At 128 background edges broaden and the staircase has lost the hanging discs. On the stairs the parser sometimes groups the tights and skirt together, badly undercounting the blue. See the second test below. With no photo the beach becomes a dark garden and the staircase disappears altogether. The sunglasses stay even with the plaza reduced to 128 pixels. The instruction itself still contains the word sunglasses.

The original crop, depth pixels, request and seed match the standalone comparison for DQ alone in all three scenes. Decoded first scenes match exactly on the stairs. The mean absolute channel differences are 7.05 on the beach and 39.53 in the plaza on a 0–255 scale. Both plaza versions still show sunglasses. The reason for this difference is under investigation. Use the complete DR series for within-run comparisons.

#### Describe the whole desired scene

DC replaces the request with a full scene description, including the desired result. The plaza caption omits the word sunglasses. The stairs specify the short off-shoulder cut. Each column still represents only one seed. DR and DC together cover 36 first renders. These are **before** Alex.

| Scene | Full vision input | 512 | 256 | 128 | Depth and words only |
|---|---|---|---|---|---|
| Beach | Green | Green | Red, long hem | Red, short hem | Red, short hem |
| Stairs | Blue body, dark lace sleeves | Blue | Blue | Blue | Blue |
| Plaza | Sunglasses | Sunglasses | Sunglasses | Visible eyes | Visible eyes |

The 768 cases show green, blue and sunglasses respectively. With no photo in the encoder, this time all three settings remained recognisable. Even without a photo, depth and the written description kept the stair rail, plaza bridge and the beach thatch roof. Conversely, lowering the photo detail sacrifices colour and gestures. At 128 on the beach, average signed lightness error across the 80 spatial cells was −16.7 L* versus −7.7 at full resolution. The visible pose moved 3.1% of image width in the 128 plaza run compared with 1.9% at 256 using Full, and 4.6% versus 2.3% using Heavy. A stronger textual description helps specify the desired scene, including where she places her hand. It does not ensure the requested change or preserve the original lighting.

**Measurement correction.** On the DC stairs at 256 the parser estimated only 2.2% blue in the lower region even though the dress looks blue. Its clothing box reaches the lower legs. A [second check](clothing_points.py) takes four small samples from the line joining the shoulders and hips, including a point 17% below the hips. Blue exceeded both other channels by 70 levels there using Full and by 71 using Heavy. Both methods agree the DR stairs at 768 have a black skirt, with a margin of just 3. At 128 on the DR stairs both see a blue skirt, with margins of 101 and 100. In the 512 beach DR case the red sleeve lifted the upper clothing percentage to 41.5%, yet neither body-centred sample exceeded 7 anywhere. This diagnostic intentionally misses sleeves. The body detectors both failed on DR beach 128. Treat those readings as missing.

#### Can a cached run be compared to the browser?

RH compares the same request at the largest vision input for each of the three locations. Each time the isolated server ran four jobs with node caching disabled. The first loads depth from a local PNG, the second estimates it live, the third uses the browser-exported graph up to the first image, and the fourth repeats the first. Within each location, all four return identical hashes at all seven points checked. These are the crop, depth map, resized map, VAE control tensor, positive conditioning tensor, sampled latent and decoded frame. All 12 jobs reported no nodes reused. All 12 images match the corresponding DQ request-alone first frame pixel for pixel.

The older DR sweep agrees on the stairs. On the beach its full-input render differs by 7.05 on average over 8-bit RGB values. On the plaza the difference is 39.53. The DR sweep changed image sizes and reused some nodes while moving between scenes. This comparison alone cannot isolate the cause. The replay shows no need to change the cropper, the map file or the text input to make those paths agree. The [ComfyUI issue about 0.44](https://github.com/Comfy-Org/ComfyUI/issues/17523) concerns a different release. Both tests here used 0.43.

#### Does the job order matter?

RK starts fresh with node reuse enabled, then repeats the 18 DR jobs in order with the same seven probes. All 18 output frames match DR pixel for pixel. On the full photos, every probe up to and including positive conditioning agrees with RH. Only the sampled latent and decoded frame differ, on plaza and beach. The reused nodes on these two jobs were the model, text encoder, VAE, empty canvas, negative encoding and control adapter loader.

RL starts fresh and repeats just the three full photos in the same order. Average absolute 8-bit RGB differences follow.

| Full photo | RK vs RH | RL vs RH | RL vs RK |
|---|---:|---:|---:|
| Stairs first | 0 | 0 | 0 |
| Plaza second | 39.53 | 39.53 | 0 |
| Beach third | 7.05 | 6.41 | 4.54 |

The smaller images and text-only entries were unnecessary to reproduce the plaza change. On the beach, removing them changed the result again. This does not isolate a stale value, quantization or a specific memory transfer. For controlled comparisons use `--cache-none`, save the graph and input hashes, then check an unchanged job. For interactive use, a fixed seed alone may be insufficient to recreate another session. See `Replay-plaza.jpg` in the local results.

### Repeating the split in other places

J2 holds the 1024 × 1280 canvas and seed 27012026 fixed. Values count direct matches among up to 96 side patches at 640 pixels wide. This diagnostic can miss a person whose clothing, face or position has changed. A high count can include repeated architecture. The steps count how long the reference stays active, out of eight. They do not express a similarity percentage.

| Scene | 2 | 3 | 4 | 5 | 6 | 8 |
|---|---:|---:|---:|---:|---:|---:|
| Beach | 1 | 1 | 1 | 7 | 13 | 85 |
| Stairs | 0 | 0 | 11 | 32 | 41 | 58 |
| Plaza | 0 | 2 | 9 | 16 | 35 | 95 |

All four beach repetitions that overlap J matched exactly at the pixel level. On the stairs the figure at the upper landing became another woman in black at three, and the navigation arrow appeared again at five. The plaza at two changed the top, both arms, the hairstyle and shoes. At four the middle of the bridge and people on it have moved. The railing and general viewpoint remain. At five the plaza resumed more of the original hand gesture. The arrow persisted in the full beach and stair controls. These inputs were screenshots. The top landing in the original already contains a more distant figure in red.

The reviewer compared the actual reference with three, four and five steps in a phone-size grid. They preferred five for both beach and plaza. The other beach takes looked more pastel to them. They also flagged remaining issues across the plaza examples. There was no stairwell vote. Five was in the same position in both grids, one seed each. Vary layout and seed in further reviews.

The [colour audit](take_colour.py) downsamples all frames to the same size and computes CIELAB chroma, C* = √(a*² + b*²), over the frame. The beach median was 19.9 in the reference. For three, four and five steps respectively it was 10.6, 12.7 and 15.1. The plaza reference was 9.5 and the trials were 9.1, 9.0 and 8.8. A single fixed saturation multiplier would have a different effect in these two settings. Changes in how much of the frame is occupied by a palm tree, the sky or white trousers can also change the statistics. This measures a difference in the palette, not the intrinsic colour of any one object.

### A different seed can change the number of people

J3 repeats cutoffs three, four and five on two additional seeds, making 27 pictures including the nine matched J2 runs. On the plaza seed 31102025 two women in near-identical clothes pose next to one another at all three cutoffs. The other six plaza images have one main subject. Across the 18 J3 frames the size check flagged precisely those three. It counts central faces with more than 62% of the largest detected face area. A pair of bystanders at equal distance can also trigger it and occlusions can make it miss. It is a review flag. The three failures share a seed, so they represent **one failing condition**.

At the beach the three-step versions change how the neckline sits and lose the hanging circular fixtures. Five keeps the fixtures in all three. Across the three seeds the median of each frame's median chroma is 10.5, 12.3 and 14.4 for three, four and five respectively, compared with 19.9 in the source. The same values for the plaza are 9.1, 8.9 and 8.9 against 9.5. On the stairs the percentage of near-black pixels ranges from a median of 39% at three to 36% at five, against 21% in the source. The upper landing on seed 13042024 acquired a small group of new people. More than one failure can be present in a picture.

The [seed study](https://arxiv.org/abs/2405.14828) motivated a check with the same two seeds under a change of wording and a change of conditioning. It does not show that another model or canvas would duplicate a subject at the same seed.

The two JN replays of the five-step image matched their respective J3 pictures pixel for pixel. On seed 31102025 all five variants containing “A second photograph a moment later” doubled the woman. Changing the opening to “A moment later” while keeping everything else the same gave one subject. Dropping the extra instruction altogether or specifying one woman also gave a single subject. The remaining comparisons include full alignment, removing the separate sentence about visitors, and leaving only the grounded text encoder or the image patch active for the last three steps. Those still doubled her. Seed 13042024 gave one woman in all eight.

The change from “second” to “moment” shifted the number of near-position tile matches from 6 to 7 on the failing seed and 17 to 16 on the comparison seed. Full alignment produced 84 and 95. This small study points toward a wording interaction with the seed. The two seeds were selected after viewing the problem. A separate list of nine test seeds is recorded in commit 815b8f1.

#### Independent wording check

JV held the two wordings, the plaza, the first five reference steps and the schedule fixed across nine new seeds. I checked the 18 frames in pairs, including crops at the raised hand. Both wordings gave one foreground woman in **all nine**. The face counter also saw one main face each. Both kept sunglasses. Hair, railings, bag position, rings, distant people and tile edges vary. Small heads on the bridge sometimes merge with their surroundings, and fingers hide one another. A visible fingertip count alone would be misleading.

Near-position tile counts had medians 16 and 18, respectively. All nine pixel pairs differed, with mean absolute channel differences of 6.26–10.37 levels out of 255. The most common source displacement was near zero in all 18 cases. The earlier discovery was useful for rescuing one seed. This follow-up gives **no measured difference in the duplicate rate**. Neither wording can promise to avoid it. The subject, view and location remain common to these trials.

### Checking the automatic scene text

The [description audit](describe.py) runs the saved 4B Krea text encoder through the local ComfyUI 0.43 TextGenerate node. This reuses the loaded model as in [KreaReason](https://github.com/shootthesound/ComfyUI-KreaReason). It is a lab alternative to the earlier larger captioner. We inspected its text before any rendering.

| Input and question | Captions containing soft focus or blur | Mentioned sunglasses when present |
|---|---:|---:|
| Three uncropped inputs, brief and direct questions that ask about focus | 5 of 6 | 3 of 4 |
| Same three after the J2 crop and resize, same questions | 4 of 6 | 3 of 4 |
| Same crops, two questions about visible elements without a focus request | 0 of 6 | 3 of 4 |

The first prompt also described a low angle in all three locations, both before and after cropping. The shorter question about visible elements invented the position of a hidden hand. The four-sentence question retained both pairs of sunglasses but mislocated the raised hand at the plaza. The questions have differences beyond the single word “focus”. These findings support manually inspecting the generated description and testing it at a fixed seed. They do not establish that the text alone causes blur. A separate three-caption test on the newly generated J2 frames correctly mentioned eyewear on the beach and plaza and omitted eyewear in the stairwell. It described both hands on the hip at the beach.

JD then rendered 18 images. It held the five-step reference, the three-step text finish, the seed and a common suffix fixed. All three manual controls reproduced the J2 five-step images pixel for pixel. Four variants used different caption requests and the last had only a generic opener and the shared suffix. These images are the first stage, before adding Alex.

| JD caption | Beach side detail | Plaza side detail | Extra people on near landing |
|---|---:|---:|---|
| Manual | .496 | .467 | None |
| Brief | .415 | .467 | Two |
| Direct | .407 | .470 | Three |
| Observe | .512 | .483 | Two |
| Contents | .495 | .460 | None |
| Minimal | .472 | .430 | Three |

Side detail reports the ratio of fine to broader variation on the side strips in [measure.py](measure.py). Both captions that described soft focus at the beach corresponded to a drop in this ratio. The direct caption did so at the plaza too, where the ratio was close to the manual version. The bridge and moving people can change this measure independently of camera focus. Sunglasses survived in all six plaza outputs even when a caption omitted them. On the lower stair landing, all six prompts contained the same request to move visitors. The reference had a person at the upper window and no group on the near landing. The four added groups indicate a real tradeoff when asking for a new take.

JF uses the exact JD direct captions for the beach and plaza and the brief stairwell caption. These are the versions with explicit blur language in each location. One test removes only the soft-focus phrase, another removes only the last visitor sentence. Keep both the original and an additional seed. A single altered clause can also move hands or faces, so inspect the rest of the picture.

### Alex on a new take

JA starts with the four-step cutoffs in J2. The short version names the outfit, pose and visible eyewear where applicable. A second version describes the tones that should already be present. Both have a direct edit and a version with the Z-Image pass. The first and composite outputs are 1024 × 1280. The posting file is enlarged by about 5.5%. The editor still runs at 1088 × 1360.

On the stairs the second version specified a dim warm face with a cheek shadow and an unchanged wall and dress. A sharply edged orange band appeared across her jaw, cheek and hair. It was present in the Klein output before Z-Image and absent from the short version. On the beach the Z-Image pass changed the lip colour and outline, even with no change to the pose instruction. Inspect the pre-texture image before assuming that more facial definition is desirable. There was no selection of the best variant by a machine score.

All six matched pairs had identical uncomposited Klein input pixels. All 12 composites preserved every pixel outside their edit areas, between 94.2% and 95.8% of each first render. Comparing the final masked versions with and without Z 0.33, the similarity to the six held-out synthetic views decreased in all six pairs. For the short prompts, beach went from .45 to .19, stairs from .59 to .46, and plaza from .47 to .35. Sunglasses, mouth shape and gaze also affect the diagnostic. This comparison shares three underlying poses and one seed. It motivates testing less denoising with the same inputs.

J5 repeats the pairs for the beach and plaza at five steps. Every pixel outside the saved edit masks matched the first generation, covering 93.0% to 95.1% of the frame. The first generation already changed some background details and softened or removed some of the original lights. Keeping it fixed through later stages cannot recover them. Across four pairs the median similarity to the six synthetic holdouts again fell with Z at 0.33. For example, on the beach with the short prompt the measurement moved from .37 to .20 and the shape and colour of the lips visibly changed. The sunglasses remained visible. The reviewer tentatively preferred the short prompt with Z in the earlier stairwell crop. Keep both versions for review.

In a subsequent beach comparison with the same four frames in view (the screenshot, five-step first render and both finishes), the reviewer preferred the short prompt with Z for the smile. That is the output whose similarity measure dropped to .20. The vote concerns the expression in this particular shot. It says little about matching the six neutral and angled portraits.

The reviewer also chose Z on the matched plaza comparison. A and B were reversed between the two grids. Both preferences are for one fixed seed. The reviewer still found the shadows in the first plaza render too sharp.

### Five decoders on each of nine sampled scenes

VD tests a [community comparison](https://www.reddit.com/r/StableDiffusion/comments/1uxz17t/krea_2_vae_comparison/) and the [Texture Fix author's matched samples](https://huggingface.co/madebyollin/texture-fix-vae-for-qwen-image-1-and-krea-2). There are three places × three seeds. For each of those nine prompts we encoded the source once and sampled once, then decoded the final latent five ways. In all nine the stock output is pixel-identical to the earlier J2 or J3 control. All 45 original PNGs are 1024 × 1280.

| Output decoder | Alternation X | Alternation Y | Stairwell nearly black | Mean absolute channel change |
|---|---:|---:|---:|---:|
| Stock Qwen | .258 | .292 | 9.38% | 0 |
| Wan 2.1 | .006 | .046 | 8.97% | 2.18 |
| HD | .035 | .004 | 48.00% | 7.64 |
| Real v10 | .033 | .009 | 14.55% | 3.90 |
| Texture Fix | .026 | .019 | 9.69% | 2.25 |

These are medians over images. Only the near-black column restricts the sample to the three stairs cases. It counts pixels below 5 in an 8-bit grayscale conversion. Channel changes are relative to the stock image. The X and Y columns give the absolute value of the mean signed amplitude at a period of two pixels, in 8-bit levels. [The implementation](decoder_check.py) uses the same low-detail tile locations across decoders at each size. At native dimensions the 21 camera comparison photos had medians .015 and .015. They differ in subject matter, exposure, size and prior processing. They are context for interpreting scale.

The HD result loses dark dress and tread detail on the stairs. The other three alternatives attenuate the stock pattern with less tonal change. The stock signal is a small fraction of one grey level, and the difference shrinks further after compression. Following the original frequencies after the 1080 × 1350 Lanczos resize gave stock X/Y .201/.220, falling to .034/.031 with a local quality-90 JPEG. Texture Fix gave .021/.012 and .010/.002 respectively. Sampling at exactly two output pixels would miss much of the original signal after the resize. The JPEG exercise does not reproduce Instagram's compression. A periodic component is also distinct from isolated coloured specks or an unnatural arm shadow.

## What did real phone files change?

We checked 21 [publicly licensed photographs](camera_controls.json) with iPhone metadata from Wikimedia Commons. Six show scenes around the Spanish square, eight cover beach or café exteriors, and seven show indoor stairs. Nineteen have a Display P3 profile, one is sRGB and one is untagged. This outdoor and indoor sample has different photographers, framing, processing histories, devices and subjects from the three personal examples. It is an input control, with no identity analysis, training or generation from these files.

The standard 4∶5 node on local ComfyUI 0.43 called its image loader, which returned values closer to the unconverted pixels in all 19 Display P3 cases. Over those photos its median mean absolute channel error against an explicit ICC conversion to sRGB was 2.93 on an 8-bit scale. It was 0.66 against the same decode with the conversion omitted. Different JPEG decoders also introduce slight differences. Converting the **same decoded pixels** before computing CIELAB raised median chroma on 19 of 19 photos. The paired median increase was 2.47 and the range was 0.74–4.95. Median lightness hardly changed overall.

The new optional **ASInfOptionalReferenceCropSRGB4x5** loader matched the independent [Pillow ICC](https://pillow.readthedocs.io/en/stable/reference/ImageCms.html) conversion followed by cropping on every tagged source. It uses the first SDR frame of tagged MPO photos. Nine files exposed another frame. An initial version skipped those files and failed a test. Untagged PNG, transparency, EXIF rotation, and the empty selector were checked separately. No production workflow was switched.

The original three inputs are screenshots with no ICC tag. Decoded channel averages were within 0.03 code values of those loaded and rescaled for the old workflow. The comparison used the same centre crop. Per-pixel mean absolute difference was 0.43 to 1.23 levels after the round trip. A colour profile fix cannot explain the later desaturation in those trials. The 21 public photos do not establish how the original social app displayed, compressed or captured a particular scene.

### The phone photos with a person in the frame

The [27 additional captures](camera_people.json) come from 27 credits. At 1080 × 1350 one detected face was cut off and one was 56 pixels wide. This left 15 front camera and 10 rear camera portraits, including one front camera flash. Face widths overlapped most often at 300–499 pixels. The following medians use only that group.

| Statistic in this width range | Front camera, 9 | Rear camera, 6 |
|---|---:|---:|
| Face width in pixels | 388 | 407.5 |
| Face shading contrast | .182 | .144 |
| Inner skin fine contrast at delivery scale | .088 | .068 |
| Face minus background median L* | +27.1 | −11.4 |
| Background edge width at 960 pixels | 2.40 (5 eligible) | 7.05 (3 eligible) |

These are different people, rooms, phones, photographer choices and exposures. The first parser is SegFormer. The second returns similar median shading (.183 and .144) and fine contrast (.093 and .068). The front camera group includes faces both darker and brighter than the surroundings. Exposure is especially variable. The middle half of the nine differences spans roughly −9 to +39 L*. Background width requires isolated transitions and excludes seven of fifteen pictures. Omitted values need not mean a sharp or a soft background.

Do not use these as target exposure or blur settings. A tightly framed selfie, a professional headshot and a full-length travel photograph occupy different parts of these measurements. In particular, none of the six plaza shots from the single-portrait RI trial belong to this width group. Use [the measurement procedure](README.md#compare-face-lighting-to-everyday-phone-portraits) and compare camera use as well as subject size.

### When a selfie includes the wrong camera

SF tested six descriptions of one bakery on three preselected seeds. A [community camera-angle comparison](https://www.reddit.com/r/StableDiffusion/comments/1pb02yu/camera_angles_comparison_zimage_turbo_vs_flux1/) and [Photoshoot examples](https://github.com/phareworks/ComfyUI-Photoshoot/blob/main/docs/GUIDE.md) motivated separating a named view from the evidence that would actually be visible. In a separate [reader discussion](https://www.reddit.com/r/RealOrAI/comments/1pack92/guess_is_this_a_real_photo/) people spotted a camera in the hand as well as an outstretched arm in an image meant to be a selfie. We explicitly looked for that kind of optical contradiction.

| Request | Visible result across the three SF seeds | Extra cost |
|---|---|---|
| Eye-level selfie | Tight face and shoulders, no obvious forearm leaving the frame in 3/3 | Could pass for a picture taken by someone else |
| Add forearm widening and exiting bottom left | Arm leads to the viewer in 3/3 | Two faces too close to the edge for our full measurement |
| Low angle, phone held below chin | Phone body visible below chin in 3/3 | The camera position becomes ambiguous |
| Low angle, underside of chin and ceiling lights | Upward view and ceiling without a phone in 3/3 | Smile changes |
| Over the shoulder | Chest still facing the camera in 3/3 | Some head turn without a body turn |
| Back visible, shoulder in foreground, head turned back | Visible back and shoulder in 3/3 | No obvious outstretched arm, weaker smile |

Median estimated head pitch was −17° for both low-angle descriptions. Describing the visible surfaces preserved a similar pitch while removing the unwanted phone. Describing a body turn raised median absolute head turn from 24° to 46°. A shoulder turn still does not establish who held the camera. The board text is often nonsense. See `SF-27012026.jpg`, `SF-13042024.jpg` and `SF-31102025.jpg` for every frame. This uses plain Turbo with the FP8 text encoder.

On the ten SF faces in the same 300–499 pixel width bin, SegFormer gives median overall local contrast .172, inner fine contrast .060 and a background edge width of 3.49. The fine value is below the .088 front phone median, close to the bottom quartile (.062). These numbers depend on lighting, age, makeup and phone processing. Matching them by adding grain or sharpened skin would need a separate comparison. They cannot establish photographic realism.

### Smooth patches indoors and outdoors

[Residual measurements](residuals.py) retain at least ten qualifying patches per image on 18 of 21 iPhone files. Three had too little flat area. The ISO split was explored after viewing the results. All 21 phone files recorded no flash, even in the stairwells. The 1080-wide camera crop and the Krea frames were resized using the same operation. The camera images usually began larger, with varied software processing, and often had prior JPEG encoding. The categories are approximate.

| Medians of per-image measurements in 8-bit levels | Images | Luma at one pixel | Luma after JPEG 90 | Chroma at one pixel |
|---|---:|---:|---:|---:|
| iPhone ISO up to 50 | 10 | .352 | .322 | .153 |
| iPhone ISO 80–100 | 3 | .629 | .464 | .236 |
| iPhone ISO 400 and above | 5 | 1.222 | .766 | .177 |
| Krea stock VD, day | 6 | .475 | .417 | .235 |
| Krea stock VD, stairs | 3 | .467 | .394 | .229 |
| Krea Texture Fix VD, day | 6 | .472 | .425 | .257 |
| Krea Texture Fix VD, stairs | 3 | .463 | .402 | .247 |

Relaxing the smoothness threshold from .95 to 1.5 gives .421 and 1.236 for the low and high ISO phone groups. Krea gives .537 and .483 for outdoor and stairs on the same nine latent samples. The pattern persists under that change. These measurements mix real detail, rounding, resizing, noise and artifacts. They cannot isolate sensor noise or predict user preference. The amount of short-scale variation was already higher on Krea daylight pictures than on the lowest-ISO phone files. That weighs against adding grain everywhere. The high-ISO group warrants a separate dim-room test. The phase-locked pattern above and the total variation here are two distinct effects.

#### Checking the ISO split on new photos

The [next sixteen phone files](check_iso.json) came from different credits. We fixed their metadata, the two ISO groups and the measurement before inspecting their pixels. The selected display size was 1080 × 1350. The comparison uses the median over photos, giving every eligible photograph one vote. Two files, low-01 and high-06, lacked ten eligible patches under either cutoff. The last column gives the range of median differences, high minus low, after dropping any one remaining photo in each group.

| Smoothness cutoff and view | ISO ≤ 50, seven photos | ISO ≥ 400, seven photos | Difference after omissions |
|---|---:|---:|---:|
| .95, first resize | .572 | 1.673 | +.687 to +1.257 |
| .95, JPEG 90 | .327 | 1.012 | +.472 to +.844 |
| 1.5, first resize | .723 | 1.756 | +.614 to +1.213 |
| 1.5, JPEG 90 | .403 | 1.126 | +.451 to +.872 |

This repeats the direction of the initial brightness result. There is substantial overlap. Even two iPhone 14 photos both recorded at ISO 50 range from .236 to 1.520. Krea daylight now falls **below** this sample's first-resize median and above its recompressed median. A fixed daylight noise target based on the first group would therefore be a poor rule. One-pixel colour variation went from .147 and .252 in the two groups to .119 and .113 after JPEG 90. Adding coloured flecks would need a separate reason.

An exploratory check restricted to shadows in the .95 run gave .798 from four low ISO images and 2.004 from seven high ISO images. Only two high ISO photos qualified for the midtone or highlight checks. All sixteen files report flash off, with exposures of .157–7.874 ms in the low group and 20–200 ms in the high group. This cannot separate scene brightness, phone processing, exposure and ISO. It does not supply a calibration for direct flash or a target for skin.

#### Tiny variations at posting size

LU holds each TH posting PNG fixed. The 18 outputs cover three scenes at just one seed, with five active treatments and a control apiece. All clean controls were pixel-exact. The numbers below are one-pixel luma variation in the same smooth patches for each scene. The [small independent experiment](https://note.com/g_f_guild/n/nfcc17684e934) motivating the wider setting used another generator, different channels and a different compression treatment. This study tests a much narrower question.

| Scene | Untreated | Independent 1.25 | Neighbouring noise, reduced in light areas, 1.25 | Independent 4.5 |
|---|---:|---:|---:|---:|
| Stairs | .460 | 1.370 | 1.251 | 4.509 |
| Stairs after JPEG 90 | .398 | .729 | .793 | 4.256 |
| Plaza | .480 | 1.363 | .864 | 4.513 |
| Plaza after JPEG 90 | .390 | .730 | .543 | 4.293 |
| Bakery | .512 | 1.384 | 1.132 | 4.465 |
| Bakery after JPEG 90 | .406 | .728 | .689 | 4.197 |

On the staircase, the weaker light-dependent setting moved the one-, two- and four-pixel measures to 1.25, 1.40 and 1.45. They are close to the high ISO medians in the first phone sample. The later set had more variation. The 4.5 setting visibly stippled the wall and cheek here, and remained high even after the quality 82 encode (2.755). In the plaza the dark-only reduction still moved the overall measurement above both daylight medians. Keep the node off as a starting point. Direct flash, dim light and daylight should be judged separately.

The PNG export revealed another effect. The saver in [ComfyUI 0.43](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/nodes.py#L1708) truncates fractional code values. The unrounded light-dependent treatment reduced the mean on the three reloaded files by .46–.50 levels. That small bias can become disproportionately important when testing almost-zero amounts.

#### Removing the half-level darkening

LW repeats the same 18 cases. The fix rounds each requested brightness increment once, then limits it to the common headroom in all three channels. All three clean PNGs matched exactly. In every edited PNG the integer increments in R, G and B were equal at every pixel. The largest absolute mean shift across all treatments, scenes and measured brightness bands was .0046 levels before JPEG encoding. This check is specific to the stored eight-bit inputs.

The 1.25-level shadow setting gave one-pixel luma variation of 1.25 on the stairs, .86 at the plaza and 1.16 in the bakery. After local quality-90 JPEG these fell to .80, .55 and .71. Adding texture to every scene can overshoot the low-ISO reference range in daylight. Leave it off by default. Local recompression is a sensitivity test. Instagram delivery can differ.

### Colour controls on the final edit

CG uses the three saved short-prompt edits with Z. Each was passed through six treatments on a CPU-only ComfyUI server. Each control PNG matched the original pixels. We sampled fixed areas of the 422 × 528 review image, after checking the actual clothing, wall and sky locations. The values below are medians. Negative b* is bluer, positive b* yellower. Higher C* means more colour, higher L* means lighter.

| Area | Source | Unchanged | Saturation 1.20 | ChromaGrade 1.0 |
|---|---:|---:|---:|---:|
| Plaza shirt, b* | −0.98 | 1.70 | 1.97 | −1.06 |
| Plaza trousers, b* | −1.57 | 1.72 | 1.92 | −1.47 |
| Plaza sky, b* | −33.27 | −28.88 | −34.47 | −32.86 |
| Beach dress, C* | 29.0 | 24.7 | 29.7 | 29.2 |
| Staircase wall, L* | 13.4 | 8.6 | 8.4 | 12.5 |

The [third-party grade](https://github.com/v3devv/ComfyUI-ChromaGrade) also increased the stair cheek lightness from 51.0 to 60.2 and the beach forehead chroma from 31.3 to 37.1. A fixed saturation boost made the beach forehead 38.5 and increased the percentage of stair pixels with any channel at 0 or 1 from 7.9% to 13.0%. The full grade brought that latter percentage to 6.7%. The [skin setting](https://github.com/v3devv/ComfyUI-ChromaGrade/blob/main/chromagrade/protect.py) estimates a colour range and offers some hue protection. It allows skin brightness to change. Check the cheeks and hair separately. Similar overall colour statistics cannot show whether a face was lit consistently or if one person's skin tone should be closer to another person's.

## What changed the shadows and the white clothing?

On the plaza scene a reviewer singled out the hard shadow on the paving between the shoes, and a yellow tint. We checked the saved PNGs at the same scale. The table reports a single physical detail on one scene. The lightness of the white fabric can change separately from its tint. Positive b* shifts toward yellow. These values depend on the encoding of the input photograph.

| Stage | White knit b* | White trousers b* | Jump across the shadow, code values out of 255 | Edge width at 1088 px |
|---|---:|---:|---:|---:|
| 4∶5 source supplied to Krea | −1.0 | −1.7 | 61.3 | 3.8 px |
| Krea first pass | +3.2 | +2.2 | 63.2 | 3.9 px |
| Krea identity alone | +4.3 | +3.5 | 64.0 | 5.3 px |
| Krea identity plus existing colour filters | +2.7 | +1.7 | 62.3 | 5.1 px |
| Klein identity from first pass | +9.4 | +7.7 | 78.5 | 1.9 px |
| Klein through Z codec alone | +9.4 | +7.7 | 76.5 | 1.9 px |
| Klein through Z at 0.33 | +12.0 | +7.5 | 70.8 | 1.3 px |

[The diagnostic](plaza_light.py) samples 39 parallel lines across one shadow, measures 20–80% widths and compensates for the slope. We used different coordinates on the original because Krea moved the subject. These are measurements of rendered images at posting scale. The reference itself includes phone processing, compression and resizing. Outdoor sunlight can produce strong contrast. The useful question is how much the *same* edge changes between these passes.

The larger shift here coincided with the full-frame Klein edit. The direction is consistent with [other editors' reports of lighting drift](https://www.reddit.com/r/comfyui/comments/1qutb2l/help_with_keeping_original_lighting_and_colors_in/). The Z round trip by itself did little to this edge. Diffusion at 0.33 changed the nearby grout and the mark on the stone. Recolouring the whole photo alone would leave these changes.

### Keeping an already generated scene

[The local composite](keep-scene.json) uses the entire first render during identity generation. Only afterwards does it accept the edit within the two head and hair silhouettes plus a short boundary transition. It can correct colour from areas close to the head, motivated by [interactive portrait harmonization](https://arxiv.org/abs/2203.08216). This is a simple CPU approximation. It does not use a trained relighting network.

* S used a floating-point boundary. The saved 8-bit masks rounded a few very faint opacities down to zero. Four of 18 files changed 1–3 pixels there by a single code value. S2 quantizes the mask before the composite. In all 18 S2 comparisons, every pixel outside the saved edit area was identical to the first render. Between 94.6 and 95.3 percent of the image was protected. These are composites of nine existing full edits, not 18 additional independent generations.
* Three UI exports in ComfyUI 0.43 reproduced the corresponding S2 Klein + colour outputs pixel-for-pixel and wrote 1080 × 1350 copies. The native output in this test was 1280 × 1600. The independent identity edit ran at 1088 × 1360. It is scaled to the generated frame before compositing.
* The reviewer preferred the first pass when inspecting the shadow. Among the localized plaza edits they accepted the Z 0.33 + local colour variant over the one using Klein alone. The stairwell still had excessive face light. The beach necklace could lose a shadow cast by the newly generated hair. Keeping the rest of the picture exactly does not establish lighting consistency. Review at both sizes.

### Testing the combined editor

The [combined workflow](combined-finish.json) and its [Klein-only version](combined-light.json) were opened in ComfyUI 0.43 and exported by the browser. The exports ran on the three saved A scenes. The beach switch was off. The stairwell used the lighter graph. The plaza used the original light instruction, Z 0.33 and the isolated edge control. All three native PNGs reproduced every channel outside the edit mask. This covered 95.0% of beach pixels, 95.3% on the stairs and 95.1% in the plaza. With the edge filter off, both posting copies matched independent Lanczos resizes of the saved native files. The stairwell edit reproduced the I trial with no extra lighting sentence exactly.

The short beach and stair prompts both repeated exactly in IC. The plaza was close to the archived staged experiments but did not reproduce them exactly. Its unmasked Klein edit differed by 0.57 on average per 8-bit channel from K. After Z, the difference from Z was 3.20. The native composite differed from S2 by 0.19 averaged over the whole picture, with a peak channel difference of 179 inside the edit. The samples used different ComfyUI versions and execution paths. Output preservation outside the mask is a separate check from reproducing a generated face across installations.

### Why the edge still looked sharp

The viewer flagged the shadow again after we restored the pixels outside the head. Our initial width check missed a difference. A similar overall width can hide a steeper centre. In response we added peak rise per row before smoothing, plus 30–70% width. These are exploratory measurements chosen after seeing this picture. The [imaging reference](https://www.imatest.com/imaging/sharpening/) explains the distinction between an edge profile and perceived sharpness.

SE compared six 1080 × 1350 exports per scene. The table reports the actual posting grid. The two comparison frames were downsampled once with the same Lanczos implementation. A changed pixel means at least one of its saved 8-bit channels differs from the unfiltered S2 posting file.

| Plaza picture | Peak rise per row | Inner width, px | Wider 20–80% width, px | Changed pixels |
|---|---:|---:|---:|---:|
| Source | 13.1 | 1.70 | 3.64 | — |
| First generated shot | 18.9 | 1.18 | 4.02 | — |
| S2 after localized identity | 18.9 | 1.18 | 4.02 | 0% |
| Global luma softening, 0.75 | 13.3 | 1.74 | 4.10 | 71.0% |
| Selected edges, 0.75 | 14.1 | 1.62 | 4.12 | 1.2% |
| Selected edges, 0.95 | 12.5 | 1.86 | 4.67 | 1.6% |
| Selected edges, 1.20 | 11.0 | 2.18 | 4.92 | 2.0% |

The [optional filter](../../custom_nodes/as_inf_scene_lock/edge.py) looks for isolated, medium-contrast brightness transitions. It can affect other contours. At 0.95 the sampled knit and tile patches stayed unchanged. Within the eyewear patch 1.7% of pixels changed by at most three levels. Across the beach and stairs 2.7% and 1.5% changed, respectively. The plaza shadow remained about 63 levels darker than the lit area. Its peak moved toward the source while the broad width moved away. This small, local effect may be hard to see on a phone. It cannot correct shadow direction, missing contact shadows, lighting geometry or a copied background.

### The sharp edge on the new plaza take

These are trials on a second framing. [The measurement code](check_shadows.py) checks file hashes before using new coordinates for a 39-column stretch of the floor between the shoes. It verifies all 250 bottom rows are identical after resizing J2 and the selected J5 edit. The discrepancy was already present before Alex was applied. A screenshot cannot tell us the original optical blur, focus, application processing, compression or camera distance. The source and new takes differ in those as well as paving and stance.

| Same posting size, one seed | Gap in brightness | Peak per row | Inner width, px | Wider width, px |
|---|---:|---:|---:|---:|
| Cropped reference | 61.2 | 13.1 | 1.70 | 3.64 |
| J2 scene and J5 with Alex | 81.0 | 33.6 | 0.84 | 1.62 |
| CG full colour match | 81.8 | 33.4 | 0.85 | 1.66 |
| SL original isolated edges | 81.0 | 32.5 | 0.89 | 1.71 |
| SL guided exposure only | 66.4 | 27.0 | 0.87 | 1.73 |
| SB edges with bright areas protected | 81.0 | 16.2 | 1.77 | 3.08 |
| SB exposure and edges | 66.4 | 13.4 | 1.77 | 3.12 |
| SQ colour, exposure and edges | 65.5 | 14.6 | 1.68 | 2.90 |

The [darktable manual](https://docs.darktable.org/usermanual/5.6/en/module-reference/processing-modules/tone-equalizer/) and [photographers' examples](https://discuss.pixls.us/t/tone-equalizer-proposal/49314) prompted an SDR exposure experiment. A [self-guided filter](https://viplab.fudan.edu.cn/vip/attachments/download/3277/Guided_Image_Filter.pdf) selects zones where the same linear RGB multiplier applies. At up to 0.75 stops, simple and guided lifts produced very similar results at this edge. Both can misinterpret a dark material as shade. For example, the median level of a black dress patch on the stairs rose from 11 to 16. The guided lift alone changed at least one stored colour channel in 60% of the plaza and 86% of the stairwell. This is a broad change.

The original edge treatment discounted the orange tile as a change of material. Normalizing the colour differences for brightness (SR) helped, but changed 17.7% of the sampled white trouser fold. SB uses the same relative colour test, restricts it by surrounding brightness and uses a 1.5 pixel radius. That edge pass alone changed 2.71% of plaza pixels, none in the selected shirt or trouser patches. The exposure and edge treatment combined changed 0.09% of the trouser patch. Other edges can still be affected. A protection mask can exclude individual regions.

The parameters were adjusted while looking at this particular edge. These numbers measure the fit to one example. All shared columns on the same boundary are correlated. [Research on shadow perception](https://people.csail.mit.edu/gdp/papers/shadows.pdf) connects transition width to light geometry and surface distance. A convincing photograph needs a range of widths. [Cast and attached shadows](https://github.com/cvlab-stonybrook/ShadowDetectionAttached) are distinct phenomena. Neither experimental control understands geometry. Leave them off by default, especially in dim indoor shots.

### Is a harsh shadow necessarily unrealistic?

A viewer preferred the **earlier corrected version** in a four-picture comparison with the source and two One Take pictures. On the new crops the shadow also falls in a different direction. This is a reason to compare the same patch of floor more carefully. The selection cannot tell us whether the viewer responded to width, brightness, or the different shoes and paving.

We checked 34 downloadable iPhone originals on Wikimedia Commons, selected eight for line measurements and recorded 35 boundaries. Five phones yielded 19 usable segments. The [full list](camera_shadows.json) credits each author and records the licence, file hash, model and software. These files supply camera examples only. A real phone can render a deeper shadow than the generated images.

* On [Liabilly Wildflower's pavement photograph](https://commons.wikimedia.org/wiki/File:Simply_Shadows.JPG), measured 30–70% width increases from 2.60 pixels at the lower leg to 2.94, 3.33 and 4.06 toward the torso. The change across the shadow stays around 103–116 grey levels.
* On [JHSmithArch's photograph of the Poe Park paving](https://commons.wikimedia.org/wiki/File:2016-10-15-PoeParkVisitorsCenter-Shadows.jpg), a leg edge spans 1.95 pixels, the torso 2.40 and the head 4.86. The brightness differences are 166, 157 and 157 levels. Another hip stretch failed the texture and alignment checks.
* On [Mike's Birds' beach photograph](https://commons.wikimedia.org/wiki/File:Shadow_(33087711486).jpg), two edges of the left leg are about 1.6 pixels wide and the hip is 2.4. One shoulder has too few clean readings. [Dieterdreist's fountain picture](https://commons.wikimedia.org/wiki/File:Disused_nasone,_viale_giulio_agricola,_Cinecitt%C3%A0,_Italia_Apr_24,_2021_05-12-39_PM.jpeg) shows a much sharper edge from a different object in the same picture.

The [outdoor-light model in Huang et al.](https://www.mcs.anl.gov/~xhuang/publications/2011_Huang_ShadowDetection_ICCV.pdf) helps explain why the partially lit area grows with the gap between object and ground. Distance from the camera, perspective, scoring direction and surface texture also matter. [Hu et al.](https://openaccess.thecvf.com/content/WACV2025/papers/Hu_Shadow_Removal_Refinement_via_Material-Consistent_Shadow_Edges_WACV_2025_paper.pdf) compare materials across a boundary. [Shor and Lischinski](https://pages.cs.huji.ac.il/danix/ShadowRemoval/shadow_eg08.pdf) show an example where a good selection over pebbles still gives a bad result. None of these studies establishes a single correct width for a generated picture.

#### Check a comparable piece of tile

The new [line measurement](shadow_line.py) corrects the rise and width for the annotated slope and uses unsmoothed display pixels on a 1350-pixel long side. It also calculates the gap on each crossing before taking the median. These numbers differ from the earlier **vertical** readings above. The comparison uses one procedure for all five images.

| Tile between the shoes | Usable crossings | Gap, levels | Peak rise per pixel | Inner width, px | 20–80% width, px |
|---|---:|---:|---:|---:|---:|
| Inspiration | 37/38 | 59.8 | 17.2 | 1.61 | 2.99 |
| Earlier version | 38/38 | 80.0 | 45.8 | 0.75 | 1.17 |
| Earlier version, exposure and edge | 38/38 | 64.5 | 15.9 | 1.73 | 2.79 |
| One Take 13042024 | 37/38 | 125.6 | 72.6 | 0.74 | 1.21 |
| One Take 31102025 | 24/38 | 125.7 | 72.6 | 0.75 | 1.22 |

Using a narrower 12-pixel sampling radius kept the two One Take gaps above 123 against 52 for the source. Increasing the radius to 21 pixels rejected the second One Take line. The first still measured 128 against 62. At the original radii, reapplying the older exposure and edge code in memory lifted the dark portion of both new examples. The gaps fell to 113 and their peak rises to about 60 and 58. Exposure alone gave those same peak rises. The edge detector intentionally excluded strong changes and missed the centres on both new frames. Expanding it globally risks softening shoes and clothing.

#### Other daylight scenes and smaller displays

TS posed Alex outdoors with shoes and a nearby object. In the courtyard, specifying left sunlight alone gave two shadows toward the left and one shaded walkway. Adding the lighting relationship and a shadow to the right put the cast shadow on the requested side in all three. It also changed the pose, the bollard or the sleeve length. The marina already showed shadows toward the right. At the café the chair and leg shadows overlap, making it hard to separate their edges. The added instruction helps in one setting but does not enforce physically consistent lighting.

On the middle courtyard seed the measured ground edge broadened from 0.69 to 0.79 to 0.96 pixels away from the raised shoe. On the last courtyard seed the bollard and leg edges both measured about 0.7. Four marina lines failed the material checks. Across the six inspected TS frames, four supported ten usable traces out of fifteen. Larger parts of the shadows were outside the frame in other shots.

| Display check | Phone examples, inner width | TS, inner width | One Take plaza | Plaza source |
|---|---:|---:|---:|---:|
| Long side 1350 | 3.13 (5 photos) | 0.74 (4) | 0.74 (2) | 1.61 |
| JPEG quality 88 | 3.04 (5) | 0.75 (4) | 0.75 (2) | 1.61 |
| JPEG then 675 | 1.66 (5) | 0.63 (3) | 0.66 (1) | 1.03 |

These are medians of per-photo medians. The [viewing test](shadow_display.py) reports coverage alongside the widths. A value below one pixel comes from interpolating between pixel centres. The phone set contains older camera models and much larger projected silhouettes than many TS frames. All four marked lines in the iPhone 14 Pro street image failed. Selection favours clean surfaces. The remaining difference after compression warrants a local test. It cannot establish how often viewers would detect it.

### Where do the deep shadows and warm colours enter?

UE compares 18 takes of the same tiled plaza with a blank request, across three seeds. In the first four rows below, Alex is off throughout. The only change in the first three is the depth path. At full strength the stance is much closer to the source. It also brings nearly black recesses, stronger contrast and a dark area behind the shoes. Without depth all three women cross their ankles or bring their feet together. With the half setting one turns the other way. The same direction shows up with both pose measuring tools.

| What the model sees | Full pose error | Heavy pose error | Near black | Contrast | Sky L* | Sky a* | Sky b* | Change in mean b* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original 4∶5 crop | — | — | 0.45% | 54.46 | 69.72 | −5.48 | −27.42 | 0.00 |
| Photo alone | 16.47 | 16.70 | 1.55% | 57.44 | 68.35 | +0.53 | −26.22 | +0.99 |
| Photo and 0.5 depth | 9.86 | 9.94 | 3.92% | 63.83 | 57.26 | −0.98 | −29.50 | −1.27 |
| Photo and 1.0 depth | 2.50 | 2.63 | 6.92% | 70.15 | 58.69 | −2.88 | −29.06 | −0.01 |
| Same settings, separate sampler after step 3 | 1.99 | 2.51 | 6.92% | 70.16 | 58.64 | −2.94 | −29.02 | 0.00 |
| Switch to Alex instead after step 3 | 2.62 | 2.73 | 4.31% | 66.42 | 63.34 | +0.34 | −29.06 | +1.96 |
| Also specify the shadow direction in both phases | 2.60 | 3.29 | 4.86% | 65.84 | 64.53 | −1.94 | −26.73 | +1.45 |

These are medians, with one observation for the source. [Measurements](plaza_compare.py) use native landmark displacements as a percentage of frame width. Colour comes from the 1080 × 1350 files. The [whole-frame estimates](take_colour.py) shrink those files to 640 × 800 before counting pixels below L* 5 and measuring the gap from the 10th to 90th lightness percentiles. Sky values are median pixels from two 270 × 94 corner windows. Blue pixels with b* below −5 occupy 70% to 93% of those windows. The remaining area can include a roof or lamp. Near-black area describes the entire picture. It cannot tell us the width of one shadow edge.

The [pinned depth loader](https://github.com/facok/comfyui-krea2-controlnet/blob/79ebfd3bd80d2180b334dd7ce57f3c9ddaa0848f/nodes.py#L584-L605) applies the strength multiplier to the block patches. It also replaces the input projection, and that part is the same at 0.5 and 1.0. The photo baseline bypasses both. Treat 0.5 as the adapter setting, never as half the original composition.

Adding a sampler boundary by itself changes pixels by an average of 1.52–1.70 levels out of 255 per channel on these native files. The scene-to-Alex change at that boundary moves them by 27.00–28.94 levels. The two earlier matching Alex frames reproduced exactly. The change in [mean b*](blocks.py) from the split scene to Alex was +1.73, +2.08 and +1.91 toward yellow. Part of the frame warmed while the sky stayed blue and became less cyan. This change replaces the prompts, model patches and reference image together. The test cannot attribute the colour shift to the portrait alone. Telling the model which way to cast the shadow helps with the second seed in particular. A dark patch remains between the shoes, and the watch, wrist, clothing and rail can all move.

## Does precision explain the colour problem?

I checked the underlying tables in [Merserk's eight-format comparison](https://huggingface.co/datasets/Merserk/Krea-2-Turbo-Checkpoint-Format-Benchmark/blob/main/TECHNICAL_REPORT.md). The [reanalysis](check_formats.py) verifies the files and pairs 240 published image measurements with 3,360 intermediate measurements. These are an external author's outputs. There are 15 prompts, two seeds each, common BF16 text encoder, Qwen VAE, 1024 square, eight steps, Euler, simple and CFG 1. This includes only two pictures per format in the portrait category. The experiments here use different framing and include photo conditioning.

| Relative to BF16 | Median LPIPS Alex | Median mean ΔE2000 | Higher saturation | More chroma noise in flat areas | Higher high-frequency power |
|---|---:|---:|---:|---:|---:|
| FP8 Scaled | .0937 | 2.59 | 15/30 | 17/30 | 10/30 |
| INT8 ConvRot | .0419 | 1.23 | 15/30 | 14/30 | 16/30 |
| GGUF Q8 | .0426 | 1.86 | 13/30 | 14/30 | 16/30 |

The median saturation shift for FP8 is +0.0000204 in the published units. It is positive for both portrait seeds. This provides little evidence of a general loss of saturation from FP8 alone. LPIPS measures how far a generated picture strays from another generated picture. In a [separate 4090 comparison](https://github.com/sztlink/lab/blob/main/README.md), INT8 also tracked BF16 more closely than FP8. [Readers comparing 20 sets](https://www.reddit.com/r/StableDiffusion/comments/1ut2rvc/krea2_bf16_vs_fp8_vs_int8_vs_gguf_vs_mxfp8_vs/) raised different concerns when they looked at fingers and fuel pumps. Inspect the requested pose, colour and surroundings on the same scene before judging formats.

## Where the choices came from

- A [community Turbo phone recipe](https://www.reddit.com/r/StableDiffusion/comments/1v9gj77/nolora_krea_2_turbo_smartphone_realism_in_6ish/) motivated L. The four-by-five scenes are our own. [Pinned sampler code](https://github.com/Comfy-Org/ComfyUI/blob/4845e7a3ffc48a6961f15824239e9042cc7d4ad1/comfy/samplers.py#L610) explains the CFG 1 result.
- Another [editor reported wardrobe leakage](https://www.reddit.com/r/comfyui/comments/1yknaky/i_ran_into_this_with_krea_2_identity_edit_v12_my/) and a tighter identity crop. Our crop is 640 × 640 at x 192, y 16 on the selected 1024 px frontal portrait. These coordinates are specific to that file.
- The [H2logs image-to-image graph](https://github.com/H2logs/Fix-plastic-skin-improve-realism/blob/main/I2I_Z_image_turbo_realism.json) motivated Z. Its outer node supplies INT8 ConvRot and the word realism. Our adaptation uses BF16 and a fixed seed, shift 3, CFG 1, five DPM++ 2M SDE steps and Beta. A larger image is never synthesized in that pass.
- [WithAnyone](https://arxiv.org/abs/2510.14975) separates identity from copying a source appearance. Review eye direction, head angle, hairstyle, expression and shadows independently.
- [Source register](sources.json) contains the detailed claims and the caveat for each test. Index counts include reposts and search leads. A model card and an author's social post about it count as one source of experience.

## Constraints and provenance

The production 017 settings are a control. The older 300-image sweep reuses a single beach input. It cannot establish performance on other scenes. Those historical outputs remain available for comparison. No feathered treatment was run in these trials.

Krea first-pass tests use the project-pinned ComfyUI 0.43.0 and fixed text instead of variable captioner output. Earlier local Klein and Z passes use ComfyUI 0.35.0. The later camera checks use a separate local copy of 0.43.0 with the project nodes. An RTX 3090 Ti was used for local samples. Some jobs include pauses for cooling, so elapsed times should not be read as a benchmark. Inspect per-case prompt.json and result.json for inputs, models and digests before generalizing.

The [Klein 9B model card](https://huggingface.co/black-forest-labs/FLUX.2-klein-9B) lists a non-commercial license. [Krea 2 Turbo](https://huggingface.co/krea/Krea-2-Turbo) has its own community license. Check model and adapter terms separately before using a workflow in a paid service.
