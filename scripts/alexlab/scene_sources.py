"""Sample public model cards and discussions about structural and scene control."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
from urllib.parse import quote

from literature import Public, SKIP, save

# Small search variations cover the model authors' distinct spellings.
QUERIES = (
    "krea-2-pose krea2-pose krea2-depth krea-2-control krea2-control krea2-scene "
    "krea-2-background krea2-inpaint krea2-lighting krea2-layout krea2-reference "
    "krea2-outpaint krea-2-character krea2-character krea2-lora-consistency "
    "moss-image-pose moss-image-light moss-image-control moss-image-depth "
    "moss-image-scene moss-image-layout moss-image-canny moss-image-camera "
    "moss-image-relight moss-image-identity moss-image-edit-hq moss-image-lora "
    "moss-image-personalization moss-image-realistic moss-image-snapshot "
    "h3-image-control h3-image-portrait h3-image-character h3-image-face h3-image-lora "
    "flux2-klein-depth flux2-klein-pose flux.2-klein-pose klein-person "
    "klein-camera klein-control klein-layout klein-albedo klein-scene klein-depth "
    "klein-likeness klein-lighting klein-swap klein-restore klein-fidelity "
    "klein-canny klein-refcontrol refcontrol-flux ref-controlnet "
    "qwen-image-edit-pose qwen-image-edit-background qwen-image-edit-lighting "
    "change-background relighting-lora pose-transfer photo-relight "
    "pose-reference lighting-transfer subject-transfer photo-composition "
    "depth-control reference-depth composition-control reference-identity "
    "z-image-pose z-image-depth z-image-control z-image-context z-image-portrait "
    "z-image-fidelity zimage-lighting zimage-controlnet zimage-reid "
    "instafame phone-look skin-realism natural-photography realistic-snapshot "
    "photo-refiner snapshot-lora identity-preservation image-harmonization"
).split()
EXPOSURE = (
    "klein-relight klein-flash klein-night klein-harmonize klein-face-swap "
    "klein-snapshot klein-nostalgia klein-style-transfer klein-color klein-shadow "
    "flux2-relight flux2-face-swap flux-2-relight klein-character-swap "
    "flux-3-image-klein flux3-klein klein-face-consistency klein-natural "
    "krea2-digicam krea2-flash krea2-camera krea-2-portrait krea2-pov krea2-photo "
    "krea2-night krea2-flashlight krea2-relight krea2-amateur krea2-candid "
    "z-image-flash z-image-digicam z-image-night z-image-relight z-image-phone "
    "zimage-flash moss-image-flash moss-image-skin moss-image-portrait "
    "moss-image-camera moss-image-swap moss-image-iphone moss-image-light "
    "qwen-image-relight qwen-image-edit-relight qwen-image-flash qwen-image-swap "
    "lighting-consistency relight-portrait face-relighting portrait-relighting "
    "portrait-lighting shadow-removal skin-tone light-transfer ic-light "
    "light-control illumination-transfer illumination-harmonization light-matching "
    "photo-harmonization snapshot-photography flash-photography on-camera-flash "
    "amateur-flash direct-flash camera-flash hard-flash night-snapshot "
    "h3-image-portrait h3-image-swap h3-image-style h3-image-identity "
    "h3-image-realism h3-image-person h3-image-candid h3-image-edit h3-image-lighting"
).split()
TARGET = re.compile(r"krea|moss|klein|flux[. _-]?[23]|z[. _-]?image|qwen[. _-]?image|"
                    r"h3[. _-]?image|photomaker|controlnet|re[-_]?light|harmoniz", re.I)
STYLE = re.compile(r"consisten|control|identity|pose|reference|photo|camera|human|real|"
                   r"background|light|depth|layout|scene|portrait|face|context|swap|"
                   r"skin|canny|harmoniz|fidelity|preserv|character|instafame|reid|edit", re.I)
OUT = re.compile(r"vide[o0]|child|girl|gguf|mlx|[. _-](q[248]|fp[48]|int[48])\b|onnx|tensorRT|"
                 r"manhwa|manga|anime|cartoon|fantasy|game|naked|adult[-_]|violent", re.I)


DECODING = (
    "krea-2-vae krea2-vae krea-vae krea2realvae krea2-hd krea2-turbo-hd krea-2-hd "
    "wan-2.1-vae wan_2.1_vae wan2.1-vae-upscale wan-vae-upscale wan2.1-vae-real "
    "qwen-image-vae qwen_image_vae qwen-image-decoder qwen-image-upscale "
    "qwen-image-pid pid-qwenimage flux2-vae flux.2-vae flux2-decoder "
    "vae-realism z-image-vae z_image_vae z-image-vae-upscale zimage-vae "
    "vae-photographic vae-photo vae-color vae-colour vae-repair vae-enhance "
    "vae-restore vae-sharp vae-grid vae-texture pid-vae pixeldit patchvae "
    "krea2-detail krea2-texture krea2-fix krea2-refiner krea2-pid "
    "krea2-omni krea-2-omni krea2-raw-turbo krea2-photo-realistic "
    "klein-vae klein-texture klein-detail klein-upscale klein-realism "
    "moss-image-vae moss-image-detail moss-image-upscale minimax-h3-image-vae "
    "image-vae-finetune krea2-raw-realism"
).split()


ATTRIBUTES = (
    "klein-preserve klein-expression klein-pose klein-emotion klein-sunglasses klein-eyes "
    "klein-eyeglasses klein-headswap klein-inpaint klein-head-swap klein-keep "
    "klein-reference klein-attribute klein-character-consistency klein-outfit "
    "flux2-identity flux-2-klein-identity klein-similarity klein-same-person "
    "krea2-expression krea2-pose krea2-emotion krea2-glasses krea2-identity "
    "krea-2-identity krea2-person krea2-head krea2-facial krea2-inpaint "
    "qwen-image-edit-expression qwen-image-edit-head qwen-image-edit-swap "
    "qwen-image-edit-consistency qwen-edit-pose qwen-edit-viewpoint qwen-image-eyes "
    "qwen-edit-preservation qwen-image-identity qwen-image-edit-angle qwen-image-glasses "
    "z-image-identity z-image-expression zimage-identity z-image-omni-portrait "
    "moss-image-character moss-image-identity moss-image-preserve moss-image-person "
    "portrait-consistency portrait-identity expression-transfer facial-expression-edit "
    "head-replacement identity-preserving identity-transfer image-identity eye-direction "
    "face-parsing celebAMask-HQ face-occlusion occlusion-segmentation glasses-segmentation "
    "sunglasses-segmentation facial-parsing glasses-detection human-parsing"
).split()


def collect(client, root, samples=120, topic="scene"):
    queries = {"scene":QUERIES,"exposure":EXPOSURE,"decoding":DECODING,"attributes":ATTRIBUTES}[topic]
    style = (re.compile(STYLE.pattern + "|night|shadow|tone|flash|swap|candid|amateur|"
                        "illumination|color|colour|snapshot|digicam|image-klein|style",re.I)
             if topic=="exposure" else STYLE)
    target=TARGET
    if topic=="decoding":
        target=re.compile(TARGET.pattern+"|wan.?2.?1|pixeldit|qwen.?image|pid.?qwen",re.I)
        style=re.compile(STYLE.pattern+"|vae|detail|texture|fix|upscale|decoder|hd|omni|pid|pixeldit",re.I)
    if topic=="attributes":
        extra="|image.?edit|pars(ing|er)|occlusion|eyeglass|glasses|celebamask|head.?swap"
        target=re.compile(TARGET.pattern+extra,re.I)
        style=re.compile(STYLE.pattern+extra+"|expression|emotion|accessor|eyes|head|eye.?direction",re.I)
    pool={}
    for q in queries:
        url=f"api/models?search={quote(q)}&sort=downloads&direction=-1&limit=100"
        for m in client.get(url,"catalog") or ():
            mid=m["id"]
            if not re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+",mid):
                continue
            if SKIP.search(mid) or OUT.search(mid) or not style.search(mid):
                continue
            if not target.search(mid+" "+" ".join(m.get("tags",[])[:14])):
                continue
            card=pool.setdefault(mid,dict(id=mid,queries=[],downloads=m.get("downloads",0),
                                           likes=m.get("likes",0)))
            card["queries"].append(q)
    def score(m):
        return m["likes"]+m["downloads"]**.5
    # Cover less discussed controls before filling the sample with popular variants.
    entries=sorted(pool.values(),key=score,reverse=True)
    by_query=[next((e for e in entries if q in e["queries"]),None) for q in queries]
    keep=list(dict.fromkeys(e["id"] for e in by_query+entries if e))[:samples]
    save(root/f"catalog-{topic}.json",dict(in_scope=entries,queries=queries,sampled=keep))
    print(topic,"candidates",len(entries),"sampled",len(keep),flush=True)
    client.cards(keep)
    for name in keep:
        if client.total>=client.limit:
            break
        client.discussions(name,6,1)
    print("New requests",client.total,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("library",type=Path)
    p.add_argument("--limit",type=int,default=325)
    p.add_argument("--topic",choices=("scene","exposure","decoding","attributes"),default="scene")
    args=p.parse_args()
    collect(Public(args.library,args.limit),args.library,topic=args.topic)
