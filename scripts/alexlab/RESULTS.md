# Which Alex workflow should I try?

Use [Alex Shade](README.md#open-alex-shade) for the next comparison. It has the same scene, portrait and lighter redraw as [Take Two](README.md#open-alex-take-two). It also saves a fourth image with optional shadow recovery. These are experiments with a fictional adult persona. We still need people to judge identity and photographic realism independently.

## One run, four places to look

Start with a fixed seed, a 4∶5 photo, **new take**, five guided steps of eight and an empty request. For more change, try four. Keep all four files.

| File | Look here first | If it went wrong |
|---|---|---|
| Scene | Pose, hands, glasses, background people, objects | Check the first caption. Try the edit switch or a small brush selection. |
| Portrait | Alex’s face, eyes, hair and shadow direction | Compare with the input portrait and the scene. The identity edit can flatten the light. |
| Light | Face after a second model redraws some details at 0.15 | Use Portrait if it kept the likeness better. |
| Shade | Face compared with the light on the shoulders | Check **Lighting decision**. Shade can leave Light untouched when the head moves. |

Krea 2 Turbo starts at 1024 × 1280. FLUX.2 Klein edits the portrait. Z-Image Turbo makes the light redraw. The three portrait versions are delivered at 1080 × 1350 for posting. This setup makes no 4K claim.

## What changed the way we work

* **Keep the face from before the redraw.** The median likeness score against six withheld Alex views fell in [36 paired edits](FINDINGS.md#retest-the-adapter-on-the-earlier-scenes). Switching to the [closest matching view](FINDINGS.md#did-the-way-we-chose-the-reference-create-that-result) gave 34 declines. These are six variants of six scenes at one identity seed. A reviewer sometimes preferred the redraw as a photograph. Do the two judgements separately.
* **Compare the face with the shoulder.** Under a hat the face started 14.3 lightness points darker. The first face edit reduced that difference to 2.1, Light to 1.9. [Shade brought it back to 10.3](FINDINGS.md#which-stage-lost-the-shadow-in-the-live-test). This measures one relationship in one image. Five of seven actual browser runs left the last two outputs identical.
* **Release the photo and keep the edit instruction active.** Try **manual**, an explicit request such as “Remove only her sunglasses”, and **Keep General Edit after photo release** on. In [one plaza across three seeds](FINDINGS.md#the-two-controls-worth-testing-first), all twelve first renders with that adapter active at the end removed the glasses. All six without it retained them. The finished browser pair confirmed the difference at one seed. Check the arms too.
* **Let particular people change sooner.** For a person who keeps reappearing, mark that area in Mask Editor and set **earlier_by** to 2. The photo guides that patch for three steps and the rest for five. On [one staircase](FINDINGS.md#where-do-the-local-changes-stop) the person disappeared and the handrail bent. A request to move visitors can itself populate [an empty landing](FINDINGS.md#what-put-visitors-on-the-right-landing).
* **Inspect the first render after changing camera style.** A [camera adapter](FINDINGS.md#does-a-camera-lora-act-like-a-filter) altered the people on the stairs and affected matching edge widths in opposite directions on two scenes. We have no general solution for excessive blur.

## A promising change for likeness

We tested one front and one three-quarter portrait against sending the same front twice. Keeping everything else fixed, the [two angles](FINDINGS.md#did-the-second-angle-help-again) improved the median face score in six of six posts, but also weakened the smile in both sunset shots. Against a single front portrait the result was five of six. These are three scenes at two edit seeds. The Alex Shade workflow above still uses one front portrait.

## How to inspect the evidence

The private study folder has a visual summary in `start.html`, matched sliders in `findings.html`, a likeness comparison in `likeness.html` and a blind background exercise in `details.html`. The latter mixes small areas from real phone shots and generated photos. Check for lighting, colour and focus differences before revealing their origin. That exercise cannot validate the face or whole image.

This repository contains the [working graph](alex-shade.json), [setup](README.md#open-alex-shade), [measurements and limitations](FINDINGS.md), [source notes](sources.json) and test scripts. The original photographs and large private gallery stay with their owner. A new clone needs the documented model assets and compatible ComfyUI environment.
