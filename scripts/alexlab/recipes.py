"""Source-led tests. Paired treatments, one image per graph, no portrait retouching.

See the notes in sources.json for reports and limitations. All variants pass
through the same serial runner. Conditioning text and parameters are written to
each case's prompt.json. Deliberately separate adaptation from replication.
"""
from __future__ import annotations

from pathlib import Path

from assets import TABLE
from experiment import (GENERAL, ID_LORA, PHRASES, SHORT_ID, WARDROBE,
                        change, config_graph, crop_portrait, frozen_scene, lora, no_style)


def asset(key):
    return Path(TABLE[key]["destination"]).name


def node(kind, **kwargs):
    return {"class_type": kind, "inputs": kwargs}


# Text-only comparisons are independent of any Alex identity test.
TEXT = {
    "beach": ("A friend photographs an adult woman in a brick-red gathered long-sleeve dress "
              "and sunglasses, one hand on her hip at a busy wooden beach bar. Noon sun falls "
              "across her right arm. Palm trunks tied with rope, stools, adults talking and a "
              "low thatch roof are visible across the frame. An empty table clips the left edge."),
    "stairs": ("On a dim restaurant staircase a young adult woman in a long-sleeved black dress, "
               "dark tights and boots has her hand on the rail and turns toward her friend, "
               "one knee bent. Full length. Phone flash on her face, a hot rectangular window "
               "above and to the left, dark walls, a few suspended brass discs on cords. "
               "Broad steps with metal edges, deep shadow beneath the handrail."),
    "plaza": ("Full length, an adult woman with straight blonde hair and dark sunglasses looks "
              "down as she stands beside a blue tiled railing in a sleeveless white knit top, "
              "white trousers, tan belt and trainers. One hand is up near her shoulder. Afternoon "
              "sun. A brick arcade, canal, bridge, iron lamps and people across the square."),
    "shop": ("In the neighborhood hardware store a 29-year-old woman with dark blonde hair "
             "is trying to read the instructions on a small box. Her friend catches her glancing "
             "back, halfway through saying something, eyebrows slightly raised. Faded blue jacket, "
             "green T-shirt. Behind her, hooks of wrenches and pliers, little orange price labels, "
             "open shelves, overhead fluorescent strip with one tube out. Framed from the knees up."),
    "empty": ("In a neighborhood hardware store, a wall of tools, hooks of wrenches and pliers, "
              "little orange price labels, open shelves, overhead fluorescent strip with one tube "
              "out. The aisle is empty. A taped cardboard box is resting on the counter."),
    "bus": ("A woman in her late twenties with dark blonde hair in a ponytail and a blue rain "
            "jacket steps off a city bus, looking over her shoulder at a friend and smiling "
            "with her mouth slightly open. Small shopping bag in one hand. Overcast afternoon. "
            "Wet pavement, people in coats, another bus, glass storefronts and a traffic sign. "
            "The friend has caught her mid-step, full length, from a few metres away."),
    "kitchen": ("A candid picture of a woman in her late twenties with long honey-blonde hair, "
                "a grey sweatshirt and a mug of tea. She squints into the window light, laughing, "
                "one shoulder higher than the other. In a shared kitchen, a dish rack, paper bags, "
                "spoons, magnets on the old fridge, a tea towel on the oven handle. Window light "
                "on one side of her face and warm ceiling light on the other."),
}
PHONE = "A quick everyday phone picture taken by a friend, rear camera at 1x. "
FOCUS = (" Ordinary photo mode. Background objects at the same distance have similar detail. "
         "The things further away are smaller but still readable.")
NEG = ("portrait mode, creamy bokeh, shallow focus, blurred background, studio portrait, "
       "fashion campaign, skin retouch, airbrushing, artificial film grain, illustration")
ALIGNED = "Close — aligned"
SHIFTED = "Balanced 75% — stronger alignment"
BESIDE = "Inspired — beside"


def sample(g, idx, *, steps=8, cfg=1., sampler="euler", scheduler="simple", seed=None):
    """Use the actual SA node for the community recipe, with explicit defaults."""
    key = str(idx)
    if sampler != "sa_node":
        change(g, key, steps=steps, cfg=cfg, sampler_name=sampler, scheduler=scheduler)
        if seed is not None:
            change(g, key, seed=seed)
        return
    a = g[key]["inputs"]
    g["640"] = node("SamplerSASolver", model=a["model"], eta=1., sde_start_percent=.2,
                    sde_end_percent=.8, s_noise=1., predictor_order=3, corrector_order=4,
                    use_pece=False, simple_order_2=False)
    g["641"] = node("BasicScheduler", model=a["model"], steps=steps, denoise=a["denoise"],
                    scheduler=scheduler)
    g[key] = node("SamplerCustom", model=a["model"], positive=a["positive"], negative=a["negative"],
                  latent_image=a["latent_image"], add_noise=True, cfg=cfg,
                  noise_seed=a["seed"] if seed is None else seed, sampler=["640", 0], sigmas=["641", 0])


def first(template, scene, seed, *, mode=BESIDE, boost=2., prompt=None, **sampling):
    g = config_graph(template, scene, seed, prompt or PHRASES[scene])
    no_style(g)
    change(g, 61, mode=mode)
    change(g, 60, value=boost)
    sample(g, 36, **sampling)
    return g


def txt(template, scene, seed, *, prompt=None, negative="", **sampling):
    g = config_graph(template, None, seed, prompt or TEXT[scene])
    # Explicitly disconnect the switch and model chain. No dangling edit paths.
    change(g, 36, positive=["30",0], negative=["31",0], model=["10",0],
           latent_image=["15",0], denoise=1.)
    change(g, 30, text=prompt or TEXT[scene])
    change(g, 31, text=negative)
    sample(g, 36, **sampling)
    return g


def scene_only(name, g):
    return name, g, {"scene": ["37",0]}, ()


def compact_edit(g):
    """Disconnect zero-weight adapters before ComfyUI validates their filenames.

    Only valid for a fixed scene, a fixed prompt and General Edit with no trigger.
    The enabled edit weights and all three reference branches stay intact.
    """
    if any(g[str(k)]["inputs"]["strength_model"] != 0 for k in (7,8,62)):
        raise ValueError("This graph still uses a style adapter")
    if g["6"]["inputs"]["trigger_words"].strip() or not g["1"]["inputs"]["image"]:
        raise ValueError("Expected an unprefixed General Edit scene")
    text = g["28"]["inputs"]["prompt"]
    if not isinstance(text,str):
        raise ValueError("Expected literal conditioning text")
    if g["16"]["inputs"]["model"] == ["62",0]:
        change(g,16,model=["6",0])
    change(g,17,on_false=["10",0])
    change(g,32,prompt=text)
    change(g,30,text=text)
    return g


def observer(template, old, scene, seed):
    """2 by 2. A named photographer in the camera clause and in the action."""
    if scene != "beach":
        return
    natural = TEXT[scene].replace("A friend photographs an adult","An adult")
    # Keep one grammatical subject and avoid making a camera a prop.
    for label, intro in (("named","A friend photographs an adult"),
                         ("unnamed","An adult")):
        body = natural.replace("An adult",intro,1)
        for prefix, clause in (("with","A quick everyday phone picture taken by a friend, rear camera at 1x. "),
                               ("without","A quick everyday phone picture, rear camera at 1x. ")):
            yield scene_only(label+"_"+prefix,txt(template,scene,seed,prompt=clause+body+FOCUS))


def observer_phrases(scene):
    base = PHRASES[scene]
    neutral = base.replace("A friend takes the picture on the sand,", "She stands on the sand,")
    return base, neutral, "A quick everyday phone picture, rear camera at 1x. "+neutral


def reference_words(template, old, scene, seed):
    """Compare wording in the edit branch against a short clothing-only request."""
    if scene != "beach":
        return
    text,neutral,phone=observer_phrases(scene)
    for name,p in (
        ("named",text),
        ("neutral",neutral),
        ("camera",PHONE+neutral),
        ("no_friend",phone),
        ("no_device","An ordinary snapshot. "+neutral),
        ("short",text.split(" A friend")[0]),
    ):
        yield scene_only(name,compact_edit(first(template,scene,seed,prompt=p)))


def repeat_controls(template, old, scene, seed):
    """V. R/no_friend is the fixed baseline. Pair one change with each seed.

    Both semantic encoders in this graph receive the reference image. The
    no_vision control keeps the edit patch but removes its separate VLM input.
    """
    _,_,p=observer_phrases(scene)
    if scene=="beach":
        replacement=(p+" The background is the quieter end of the bar. A couple walks by "
                     "the water on the left. A server in a blue shirt is behind the counter.")
    else:
        replacement=p+" Change the arrangement of the background and the people behind her."
    for name,mode,boost in (
        ("repeat",BESIDE,2.), ("aligned",ALIGNED,2.), ("shift",SHIFTED,2.),
        ("half","Balanced — partial alignment",2.), ("one",BESIDE,1.),
        ("low",BESIDE,.5), ("no_vision",BESIDE,2.), ("new_area",BESIDE,2.),
        ("less_ge",BESIDE,2.),
    ):
        g=compact_edit(first(template,scene,seed,mode=mode,boost=boost,
                             prompt=replacement if name=="new_area" else p))
        if name=="no_vision":
            for k in ("32","33"):
                del g[k]["inputs"]["image"]
        if name=="less_ge":
            change(g,6,strength_model=.7)
        yield scene_only(name,g)


# Adjacent-frame study. No clothing recolour, explicit photographer, style stack,
# positional warp, identity portrait or automatic prompt writer in the first stage.
ADJACENT = {
    "beach": ("An ordinary phone photo of an adult woman in dark sunglasses and a sage-green "
              "gathered dress with long sleeves at a busy outdoor beach bar. One hand on her hip, "
              "the other down, her head turned toward the camera with a slight smile. Strong "
              "afternoon sun and hard shadows. Sand, palm trunks, rope, wooden stools and a "
              "thatch roof. The people at the counter are legible in the background."),
    "stairs": ("An ordinary phone photo of an adult woman looking back toward the camera "
               "on a dim indoor staircase. Her hand rests on the brass rail, one knee bent. "
               "Short black off-shoulder dress, long sleeves, black tights and ankle boots. "
               "Warm light, a bright window over the upper landing, hanging gold discs on the "
               "left and dark steps with metal edges on the right."),
    "plaza": ("An ordinary phone photo of an adult woman looking down to the side in dark "
              "sunglasses. Full length, white high-neck sleeveless top, belted white trousers "
              "and trainers. She stands by a blue ceramic railing, one hand raised beside her "
              "shoulder. Noon light, canal, bridge, brick arches, iron lamps and blue sky."),
}
NEXT = (" A second photograph a moment later, from almost the same spot. Keep the pose, "
        "framing, colours and focus. Small movements in her hands and hair. Other visitors "
        "stand in new positions.")
MOMENT = NEXT.replace("A second photograph a moment later","A moment later")


def split_euler(g, n, tail):
    """Keep 8 Euler steps. Only change the role of the reference after n of them.

    Both halves share the same schedule. No new noise on the second segment.
    Test 'same' against the unbroken eight-step path before attributing drift.
    """
    a = g["36"]["inputs"]
    if not (a["steps"]==8 and a["cfg"]==1. and a["sampler_name"]=="euler"
            and a["scheduler"]=="simple" and 0<n<8):
        raise ValueError("Unexpected split schedule")
    shared = {k:a[k] for k in ("model","steps","cfg","sampler_name","scheduler",
                                "positive","negative")}
    shared["noise_seed"]=a["seed"]
    g["721"]=node("KSamplerAdvanced",**shared,add_noise="enable",
                  latent_image=a["latent_image"], start_at_step=0, end_at_step=n,
                  return_with_leftover_noise="enable")
    if tail=="beside":
        g["722"]=node("Krea2EditModelPatch",**g["16"]["inputs"])
        change(g,722,ref_position="beside (right of target)")
        shared["model"]=["722",0]
    elif tail=="weak":
        g["722"]=node("Krea2EditModelPatch",**g["16"]["inputs"])
        change(g,722,ref_boost=.1)
        shared["model"]=["722",0]
    elif tail=="vision":
        shared["model"]=["10",0]
    elif tail=="patch":
        shared.update(positive=["30",0],negative=["31",0])
    elif tail=="text":
        shared.update(model=["10",0],positive=["30",0],negative=["31",0])
    elif tail!="same":
        raise ValueError(tail)
    g["36"]=node("KSamplerAdvanced",**shared,add_noise="disable",latent_image=["721",0],
                 start_at_step=n,end_at_step=8,return_with_leftover_noise="disable")


def adjacent(template,old,scene,seed):
    """Keep the original canvas and camera. Each treatment changes one link or value."""
    for label,mode,boost in (
        ("aligned",ALIGNED,2.), ("beside",BESIDE,2.), ("quarter",SHIFTED,2.),
        ("one",ALIGNED,1.), ("half",ALIGNED,.5), ("tenth",ALIGNED,.1),
        ("tiny",ALIGNED,.015), ("same4",ALIGNED,2.),
        ("text2",ALIGNED,2.), ("text4",ALIGNED,2.), ("text6",ALIGNED,2.),
        ("weak4",ALIGNED,2.), ("beside4",ALIGNED,2.),
        ("beside_first4",BESIDE,2.),
        ("soft256",ALIGNED,2.), ("soft128",ALIGNED,2.),
        ("soft64",ALIGNED,2.), ("no_clause",ALIGNED,2.),
    ):
        p=ADJACENT[scene]+(NEXT if label!="no_clause" else "")
        g=compact_edit(first(template,scene,seed,mode=mode,boost=boost,prompt=p))
        if label.startswith("soft"):
            # Keep the original in both VL encoders. Reduce fine-scale detail only
            # in the reference image passed through the VAE edit branch.
            width=int(label[4:])
            g["713"]=node("ImageScale",image=["13",0],upscale_method="area",
                          width=width,height=width*5//4,crop="disabled")
            change(g,14,pixels=["713",0])
            change(g,16,source_image=["713",0])
        elif label=="beside_first4":
            split_euler(g,4,"beside")
            change(g,722,ref_position="aligned (trained)")
        elif label[-1] in "23456":
            split_euler(g,int(label[-1]),label[:-1])
        yield scene_only(label,g)


def timing(template,old,scene,seed):
    """Keep 8 steps, vary the number of steps with full reference conditioning."""
    for stop in (2,3,4,5,6,8):
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,
                             prompt=ADJACENT[scene]+NEXT))
        if stop<8:
            split_euler(g,stop,"text")
        yield scene_only(f"text{stop}" if stop<8 else "aligned",g)


def describe_take(g, question, *, request=None):
    """Run one caption on the same crop and keep the exact conditioning text for review."""
    from describe import caption
    g["726"]=caption(["11",0],["13",0],question)
    g["727"]=node("StringConcatenate",string_a="An ordinary phone photo of an adult woman.",
                  string_b=["726",0],delimiter=" ")
    g["728"]=node("StringConcatenate",string_a=["727",0],string_b=NEXT,delimiter="")
    text=["728",0]
    if request is not None:
        g["729"]=node("StringConcatenate",string_a=text,string_b=request,delimiter=" ")
        text=["729",0]
    g["730"]=node("PreviewAny",source=text)
    change(g,32,prompt=text)
    change(g,30,text=text)
    return text


def caption_test(template,old,scene,seed):
    """Fix the five-step cutoff and vary only the text in the two encoders."""
    from describe import REQUESTS
    for label in ("manual","brief","direct","observe","contents","minimal"):
        p=ADJACENT[scene] if label=="manual" else "An ordinary phone photo of an adult woman."
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,prompt=p+NEXT))
        if label in REQUESTS:
            describe_take(g,REQUESTS[label])
        else:
            g["731"]=node("PrimitiveStringMultiline",value=p+NEXT)
            g["730"]=node("PreviewAny",source=["731",0])
            change(g,32,prompt=["731",0])
            change(g,30,text=["731",0])
        split_euler(g,5,"text")
        yield label,g,{"scene":["37",0]},("730",)


def channel_controls(template,old,scene,seed):
    """Keep Turbo and noise constant. Compare each path for the last four steps."""
    for label in ("same","text","vision","patch","vision_only","text_only"):
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,
                             prompt=ADJACENT[scene]+NEXT))
        if label.endswith("_only"):
            change(g,36,model=["10",0],latent_image=["15",0],denoise=1.)
            if label=="text_only":
                change(g,36,positive=["30",0],negative=["31",0])
        else:
            split_euler(g,4,label)
        yield scene_only(label,g)


def margins(template,old,scene,seed):
    """Same step switch with and without the right-side navigation icon.

    Crop the screenshot via the fixed-ratio input. The gallery needs the
    actual conditioning frame because the zoom changes all tile locations.
    """
    if scene not in ("stairs","beach"):
        return
    for label,width in (("normal",1.),("trim",.96)):
        for n in (4,5,8):
            g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,
                                 prompt=ADJACENT[scene]+NEXT))
            change(g,1,crop_w=width)
            if n<8:
                split_euler(g,n,"text")
            yield label+str(n),g,{"scene":["37",0],"source":["13",0]},()


def singular(template,old,scene,seed):
    """Same image, placement and seed. Change only the sentence about a second take."""
    for alignment,mode in (("quarter",SHIFTED),("beside",BESIDE)):
        for caption,clause in (
            ("second",NEXT),
            ("moment",MOMENT),
            ("plain",""),
        ):
            p=ADJACENT[scene]+clause
            g=compact_edit(first(template,scene,seed,mode=mode,boost=2.,prompt=p))
            yield scene_only(f"{alignment}_{caption}",g)


# Text actually emitted by the local Krea 4B encoder on the JD inputs.
# Retain punctuation and remaining phrases exactly for this comparison.
AUTOCAP = {
    "beach": (
        "An ordinary phone photo of an adult woman. A woman in a green off-shoulder dress stands "
        "confidently, hand on hip, gazing at the camera with a slight smile. She wears dark "
        "sunglasses and a delicate necklace. Behind her, a sandy beach party buzzes with people under "
        "thatched huts and palm trees. Bright daylight illuminates the scene, with soft focus on the "
        "background crowd, emphasizing her as the central figure.",
        ", with soft focus on the background crowd"),
    "stairs": (
        "An ordinary phone photo of an adult woman. A woman stands on a staircase in a modern, dimly "
        "lit interior, leaning against a railing adorned with hanging gold discs. The camera captures "
        "her from a slightly low angle, framing her in profile. She wears a black off-shoulder dress "
        "and sheer tights, with high heels. Soft ambient lighting highlights the decor, while the "
        "background remains softly blurred, emphasizing her poised stance and calm, direct gaze.",
        ", while the background remains softly blurred"),
    "plaza": (
        "An ordinary phone photo of an adult woman. A woman in a white ribbed crop top and trousers "
        "stands on a tiled bridge, gazing downward with sunglasses. Her hand gestures near her chest, "
        "nails painted white. Behind her, a grand, arched building looms under bright sun. The scene "
        "is framed by ornate blue-and-white tiles, with soft focus on the background, emphasizing her "
        "stylish, sunlit pose.",
        ", with soft focus on the background"),
}


def scene_clauses(template,old,scene,seed):
    """Test two clauses independently against the same JD text."""
    cap,soft=AUTOCAP[scene]
    if cap.count(soft)!=1 or NEXT.count(" Other visitors")!=1:
        raise ValueError("Check literal captions and suffixes")
    for label,prompt in (
        ("replay",cap+NEXT),
        ("omit_focus",cap.replace(soft,"")+NEXT),
        ("omit_visitors",cap+NEXT.split(" Other visitors")[0]),
    ):
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,prompt=prompt))
        split_euler(g,5,"text")
        yield scene_only(label,g)


# Omit depth-of-field adjectives, visitors injected by the suffix and camera
# movement jargon. Keep the two sentences intact when swapping their order.
# Extra details describe the place, without changing the subject's instructions.
PLACE={
    "beach": (
        "An adult woman in a sage green gathered dress with long sleeves and dark sunglasses "
        "rests one hand on her hip and gives the camera a slight smile.",
        "Afternoon sun falls on a lively outdoor beach bar.",
        "Adults talk across the counter under a thatch roof. Rope loops around the palm "
        "trunks. The legs of the wooden stools cast thin shadows on the sand."),
    "plaza": (
        "Full length, an adult woman wearing dark sunglasses, a white high-neck top, "
        "white belted trousers and trainers looks down, one hand raised near her shoulder.",
        "A blue ceramic railing overlooks a sunny city square at noon.",
        "Brick arches line the far side of the water. Small groups cross the footbridge "
        "between iron lamps. White clouds break up the blue sky over the roof tiles."),
    "stairs": (
        "An adult woman in a short black dress with long sleeves, dark tights and ankle boots "
        "looks back at the camera with one hand on the rail and one knee bent.",
        "Direct flash in a dim restaurant stairwell.",
        "Thin chains suspend brass discs beside a dark railing. A bright rectangular window "
        "glows above the landing. Metal strips run along the dark steps on the right."),
}


def vision_graph(template,scene,seed,caption="",*,projection="1",cap=1145):
    """Image tokens in the language model. No latent reference or edit LoRA.

    The 4:5 image at 916 by 1145 approximates TextEncodeKrea2's 1 Mi-pixel
    resize. Our encoder only reduces larger inputs. Keep small inputs native.
    """
    g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,prompt=caption))
    # first() treats "" as a request for the pre-written caption. Set it last.
    change(g,32,prompt=caption,image=[projection,0],grounding_px=cap,system_prompt="")
    change(g,30,text=caption)
    change(g,36,model=["10",0],positive=["32",0],negative=["31",0],
           latent_image=["15",0],denoise=1.)
    return g


VISION_BRIEF=("An ordinary phone photograph taken a moment later. "
              "Keep the pose, the clothes, the light and the framing.")


def vision_only(template,old,scene,seed):
    """Shared image-only recipe, two resolutions, two prompts, timed controls."""
    words=ADJACENT[scene]+NEXT
    yield scene_only("blank",vision_graph(template,scene,seed))
    yield scene_only("blank_small",vision_graph(template,scene,seed,cap=512))
    yield scene_only("short",vision_graph(template,scene,seed,VISION_BRIEF))
    for label in ("caption","early","joint"):
        if label=="joint":
            g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,prompt=words))
        else:
            g=vision_graph(template,scene,seed,words,projection="13",cap=768)
        if label!="caption":
            split_euler(g,5,"text")
        yield scene_only(label,g)


def beta57(g,index=36,*,method="euler",skip=0):
    """Comfy's Beta(0.5, 0.7) and a native sampler. Default beta uses .6, .6."""
    a=g[str(index)]["inputs"]
    if skip not in (0,1) or a["steps"]!=8 or a["denoise"]!=1.:
        raise ValueError("Check eight-step schedule and start")
    g["750"]=node("BetaSamplingScheduler",model=a["model"],steps=a["steps"],alpha=.5,beta=.7)
    g["751"]=node("KSamplerSelect",sampler_name=method)
    sigmas=["750",0]
    if skip:
        g["752"]=node("SplitSigmas",sigmas=sigmas,step=skip)
        sigmas=["752",1]
    g[str(index)]=node("SamplerCustom",model=a["model"],positive=a["positive"],
                       negative=a["negative"],latent_image=a["latent_image"],
                       add_noise=True,noise_seed=a["seed"],cfg=a["cfg"],
                       sampler=["751",0],sigmas=sigmas)


def vision_schedule(template,old,scene,seed):
    """Does passing the initial photograph through the VAE affect full denoise?

    Compare against VE blank. Change decoder, schedule, weights, starting
    content, then noise. Keep the vision input unchanged throughout.
    """
    for label in ("wan","beta","rank64","rank256","stored","lower","lower_empty"):
        g=vision_graph(template,scene,seed)
        change(g,12,vae_name=asset("wan_vae"))
        if label not in ("wan","beta"):
            change(g,10,unet_name=asset("raw"))
            key="distill" if label=="rank64" else "distill256"
            change(g,36,model=lora(g,748,["10",0],asset(key)))
        if label in ("stored","lower"):
            change(g,13,upscale_method="nearest-exact")
            change(g,36,latent_image=["14",0])
        if label!="wan":
            beta57(g,skip=int(label in ("lower","lower_empty")))
        yield scene_only(label,g)


def setting_order(template,old,scene,seed):
    who,where,objects=PLACE[scene]
    for label,lines in (("subject",(who,where)),("place",(where,who)),
                        ("subject_detail",(who,where,objects)),("place_detail",(where,objects,who))):
        p=" ".join(("A phone picture a moment later.",*lines,
                    "Keep her pose, the framing and the light."))
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,prompt=p))
        split_euler(g,5,"text")
        yield scene_only(label,g)


def decoder_test(template,old,scene,seed):
    """Branch five ways at the last sampled tensor. Leave reference encoding alone."""
    split=4 if scene=="stairs" else 5
    g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,
                         prompt=ADJACENT[scene]+NEXT))
    split_euler(g,split,"text")
    outputs={"scene":["37",0]}
    if g["37"]["inputs"]!={"vae":["12",0],"samples":["36",0]}:
        raise ValueError("Check reference VAE and sampler")
    for k,name in enumerate(("wan","hd","real","texture"),371):
        g[str(k)]=node("VAELoader",vae_name=asset(name+"_vae"))
        g[str(k+4)]=node("VAEDecode",samples=["36",0],vae=[str(k),0])
        outputs["fix" if name=="texture" else name]=[str(k+4),0]
    yield f"text{split}",g,outputs,()


def plaza_sun(template,old,scene,seed):
    """Keep the plaza framing and vary only the phrase about the noon sun."""
    if scene!="plaza":
        raise ValueError("This prompt is calibrated for the outdoor plaza")
    for label,description in (
        ("noon","Noon light"),
        ("ambient","Natural ambient shadows"),
        ("sky","Noon sun, blue skylight fills the shadows"),
        ("bounce","Noon sun, light from the pale ground bounces into the shade"),
        ("haze","Noon sun through a thin veil of haze, faint soft-edged shadows"),
        ("phone","Noon sun, the phone lifts dark areas slightly, detail in the shade"),
    ):
        p=ADJACENT[scene].replace("Noon light",description)+MOMENT
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,prompt=p))
        split_euler(g,5,"text")
        yield scene_only(label,g)


def doubling(template,old,scene,seed):
    """Reproduce a double subject and isolate language from conditioning."""
    for label,clause,stop,tail in (
        ("second",NEXT,5,"text"),
        ("moment",MOMENT,5,"text"),
        ("no_visitors",NEXT.split(" Other visitors")[0],5,"text"),
        ("plain","",5,"text"),
        ("one"," One woman in the foreground. The other visitors are behind the railing.",5,"text"),
        ("vision_tail",NEXT,5,"vision"),
        ("patch_tail",NEXT,5,"patch"),
        ("aligned",NEXT,8,"same"),
    ):
        g=compact_edit(first(template,scene,seed,mode=ALIGNED,boost=2.,
                             prompt=ADJACENT[scene]+clause))
        if stop<8:
            split_euler(g,stop,tail)
        yield scene_only(label,g)


def edit_focus(template, old, scene, seed):
    for n,g,s,x in camera_edit(template,old,scene,seed):
        compact_edit(g)
        # R showed that this action routinely adds a visible photographer.
        for key, field in ((32, "prompt"),(30,"text")):
            p=g[str(key)]["inputs"][field]
            change(g,key,**{field:p.replace("A friend takes the picture on the sand,",
                                             "She stands on the sand,")})
        yield n,g,s,x


def native_styles(template, old, scene, seed):
    """Test the same named style LoRAs with and without the GE adapter."""
    for edit in (False,True):
        if edit and scene not in PHRASES:
            continue
        prefix = "A quick everyday phone picture, rear camera at 1x. "
        if edit:
            content = PHRASES[scene].replace("A friend takes the picture on the sand,",
                                             "She stands on the sand,")
        else:
            content = TEXT[scene].replace("A friend photographs an adult", "An adult")
        p = prefix+content+FOCUS
        for name,adapter,k in (("plain",None,0.),("slider08","phone",.8),
                               ("slider15","phone",1.5),("mobile07","mobile",.7),
                               ("seedra09","seedra",.9)):
            if edit:
                g=compact_edit(first(template,scene,seed,prompt=p))
                idx, base = 16, ["6",0]
            else:
                g=txt(template,scene,seed,prompt=p)
                idx, base = 36, ["10",0]
            if adapter:
                change(g,idx,model=lora(g,518,base,asset(adapter),k))
            yield scene_only(("edit_" if edit else "text_")+name,g)


def quant(template, old, scene, seed):
    """Independently change the generator and text encoder checkpoint precision."""
    for gen in ("turbo","turbo_bf16"):
        for te in ("krea_text","krea_text_bf16"):
            p=TEXT[scene].replace("A friend photographs an adult", "An adult")
            g=txt(template,scene,seed,prompt=p)
            change(g,10,unet_name=asset(gen))
            change(g,11,clip_name=asset(te))
            yield scene_only(("bf" if gen.endswith("bf16") else "fp")+"_"+
                             ("bf" if te.endswith("bf16") else "fp"),g)


def ancestral(template,old,scene,seed):
    """Unassisted Turbo before any persona. Only one setting changes per contrast."""
    indoor=scene=="stairs"
    text=(("Vertical phone photo taken with harsh direct flash at night. " if indoor
           else "Vertical phone photo taken outside in the afternoon. ")
          +TEXT[scene].replace("A friend photographs an adult","An adult"))
    conditions=[
        ("e8","euler","simple",8,"",0.),
        ("a8","euler_ancestral","simple",8,"",0.),
        ("ab8","euler_ancestral","beta",8,"",0.),
        ("ab14","euler_ancestral","beta",14,"",0.),
    ]
    if indoor:
        conditions.extend((("tag","euler_ancestral","beta",8,"n1ghtfl4sh, ",0.),
                           ("night08","euler_ancestral","beta",8,"n1ghtfl4sh, ",.8)))
    else:
        conditions.extend((("b8","euler","beta",8,"",0.),
                           ("l8","lcm","simple",8,"",0.)))
    for label,method,sched,steps,tag,k in conditions:
        g=txt(template,scene,seed,prompt=tag+text,sampler=method,scheduler=sched,steps=steps)
        if k:
            change(g,36,model=lora(g,518,["10",0],asset("night"),k))
        yield scene_only(label,g)


def sampler_pairs(template, old, scene, seed):
    """Published Turbo settings plus controls. Same baseline adapter and reference."""
    for name, sampler, sched, steps, boost in (
        ("base", "euler", "simple", 8, 2.),
        ("lcm8", "lcm", "simple", 8, 2.),
        ("lcm10", "lcm", "simple", 10, 2.),
        ("beta", "euler", "beta", 8, 2.),
        ("heun_sgm", "exp_heun_2_x0", "sgm_uniform", 8, 2.),
        ("heun_simple", "exp_heun_2_x0", "simple", 8, 2.),
        ("sgm", "euler", "sgm_uniform", 8, 2.),
        ("sa", "sa_node", "simple", 8, 2.),
        ("sa09", "sa_node", "simple", 8, .9),
        ("base09", "euler", "simple", 8, .9),
        ("general4", "euler", "simple", 8, 4.),
    ):
        g = first(template, scene, seed, sampler=sampler,
                  scheduler=sched, steps=steps, boost=boost)
        yield scene_only(name, compact_edit(g))


# Keep the subject, camera, garment, place, objects and light constant.
# The replacement sentence changes the relationship between hands and objects.
MOMENTS={
    "shop":(
        "A phone photo in a grocery store. A 28-year-old woman with dark blonde hair "
        "in a faded denim jacket over a green T-shirt beside the fruit display.",
        "She has a yellow pear in one hand and a brown paper bag in her other hand.",
        "She lowers a yellow pear halfway into the brown paper bag she holds open with her other hand.",
        "Green crates, clementines, small white price labels and a row of overhead fluorescent strips. "
        "The light from one strip is reflected on the fruit."),
    "kitchen":(
        "A phone photo in a small shared kitchen. A 28-year-old woman with dark blonde hair "
        "in a loose grey sweatshirt beside the sink.",
        "She has a steel kettle in one hand and a blue mug on the counter in front of her.",
        "She tips the steel kettle with one hand, a stream of water falling into the blue mug "
        "on the counter in front of her.",
        "A dish rack, spoons, fridge magnets and a tea towel on the oven handle. Window light "
        "from the left of the photo reflects off the kettle."),
    "bakery":(
        "A phone photo in a neighbourhood bakery. A 28-year-old woman with dark blonde hair "
        "in a teal sweater near the door.",
        "She has one hand on the silver door handle and a paper bag under her other arm.",
        "She pulls the silver door handle with one hand, opening the door halfway as she steps "
        "outside with a paper bag tucked under her other arm.",
        "A chalkboard, a few parked bikes and the kerb across the street. Sky light reaches "
        "through the doorway onto the floor."),
}


def camera_words(scene):
    """Translate a camera concept to evidence visible in the frame.

    Fixed bakery, source-free, one adult. Compare paired low, eye-level and
    turning variants at the same seed. No orientation keywords in the suffix.
    """
    if scene!="bakery":
        raise ValueError(scene)
    person=("A 28-year-old woman with dark blonde hair, in a teal sweater. "
            "She looks towards the lens with a small smile.")
    place=("Inside a neighbourhood bakery. A blackboard and racks of loaves, "
           "the glass door in one corner. Daylight from the street.")
    for label,shot in (
        ("selfie_plain","An eye-level selfie."),
        ("selfie_arm","An eye-level selfie. Her forearm gets wider towards the lens "
                      "and runs out through the bottom left corner."),
        ("selfie_low","A low-angle selfie. She holds her phone below her chin and points it up."),
        ("selfie_ceiling","A low-angle selfie. Her jaw is nearest, the underside of her "
                          "chin is visible and the ceiling lights are behind her head."),
        ("selfie_turn","An over-the-shoulder selfie."),
        ("selfie_twist","An over-the-shoulder selfie. Her back faces us with one shoulder "
                        "in the foreground. Her head turns back towards the lens."),
    ):
        prompt=f"Head and shoulders. {shot} {person} {place}"
        yield label,prompt


def selfie(template,old,scene,seed):
    for label,prompt in camera_words(scene):
        yield scene_only(label,txt(template,scene,seed,prompt=prompt))


def unposed(template,old,scene,seed):
    """Paired on/off tests. Shift 6 as flow is one reading of the model card."""
    head,_,moving,tail=MOMENTS[scene]
    text=" ".join((head,moving,tail))
    for label in ("simple","ancestral","flow6"):
        for enabled in (False,True):
            g=txt(template,scene,seed,prompt=text)
            model=["10",0]
            if enabled:
                model=lora(g,748,model,asset("unposed"),1.)
            if label=="flow6":
                g["749"]=node("ModelSamplingAuraFlow",model=model,shift=6.,sampling="flow")
                model=["749",0]
            change(g,36,model=model)
            if label!="simple":
                beta57(g,method="euler_ancestral")
            yield scene_only(label+("_on" if enabled else "_off"),g)


def diversity(template,old,scene,seed):
    """Same initial noise. Both controls split after step two and continue."""
    head,_,moving,tail=MOMENTS[scene]
    text=" ".join((head,moving,tail))
    for label in ("off","early"):
        g=txt(template,scene,seed,prompt=text)
        split_euler(g,2,"same")
        if label=="early":
            change(g,721,model=lora(g,748,["10",0],asset("sda"),1.))
        yield scene_only(label,g)


def action(template,old,scene,seed):
    head,still,moving,tail=MOMENTS[scene]
    for label,clause in (("objects",still),("action",moving)):
        text=" ".join((head,clause,tail))
        yield scene_only(label,txt(template,scene,seed,prompt=text))


def snapshots(template,old,scene,seed):
    """First screening across three actions. Matched bare and trigger controls."""
    head,_,moving,tail=MOMENTS[scene]
    original=" ".join((head,moving,tail))
    for label,key,weight,prefix in (
        ("bare",None,0.,""), ("snap05","snapshot05",.85,""),
        ("v2","casual2",.85,""), ("word",None,0.,"candid_snap, "),
        ("v2_word","casual2",.85,"candid_snap, "), ("rh2","mobile2",.7,""),
    ):
        g=txt(template,scene,seed,prompt=prefix+original)
        if key:
            change(g,36,model=lora(g,748,["10",0],asset(key),weight))
        yield scene_only(label,g)


def steer(template,old,scene,seed):
    """Keep the original FP8 Krea photo encoder path and the seed fixed."""
    for label, direction, weight, window in (
        ("plain","blur",0.,"all"),
        ("clear","blur",-.3,"all"),
        ("soft","blur",.3,"all"),
        ("texture","detail",.3,"all"),
        ("quiet","detail",-.3,"all"),
        ("late","blur",-.3,"last_two"),
    ):
        g=vision_graph(template,scene,seed,VISION_BRIEF)
        if weight:
            g["842"]=node("AlexLabKreaSteer",model=["10",0],direction=direction,
                          strength=weight,window=window)
            change(g,36,model=["842",0])
        yield scene_only(label,g)


def eta_test(template,old,scene,seed):
    """Paired DPM++ 2M SDE with the same CPU Brownian noise source."""
    for name,eta,method in (
        ("euler",None,None),("zero",0.,"midpoint"),("quarter",.25,"midpoint"),
        ("half",.5,"midpoint"),("one",1.,"midpoint"),("heun_half",.5,"heun"),
    ):
        g=vision_graph(template,scene,seed,VISION_BRIEF)
        if eta is not None:
            a=g["36"]["inputs"]
            g["843"]=node("SamplerDPMPP_2M_SDE",solver_type=method,eta=eta,
                          s_noise=1.,noise_device="cpu")
            g["844"]=node("BasicScheduler",model=a["model"],steps=a["steps"],
                         denoise=a["denoise"],scheduler=a["scheduler"])
            g["36"]=node("SamplerCustom",model=a["model"],positive=a["positive"],
                        negative=a["negative"],latent_image=a["latent_image"],
                        noise_seed=a["seed"],add_noise=True,cfg=a["cfg"],
                        sampler=["843",0],sigmas=["844",0])
        yield scene_only(name,g)


def res_samplers(template,old,scene,seed):
    """One graph, one prompt. Retain the photograph but no aligned patch."""
    for label,sampler,scheduler in (
        ("euler","euler","simple"),("lcm","lcm","simple"),
        ("multi","res_multistep","simple"),("two","res_2s","simple"),
        ("multi_bong","res_multistep","bong_tangent"),("two_bong","res_2s","bong_tangent"),
    ):
        g=vision_graph(template,scene,seed,VISION_BRIEF)
        sample(g,36,sampler=sampler,scheduler=scheduler)
        yield scene_only(label,g)


CONTACT={
    "shop":(
        "The rim of the open brown paper bag hides the lower half of a yellow pear. "
        "Her fingers curl around the visible top of the pear, her other hand grips the bag.",
        "The open brown paper bag is in front of her waist, close to the camera."),
    "kitchen":(
        "Her hand grips a tilted steel kettle. A narrow continuous stream of water connects "
        "the raised spout to the inside of a blue mug on the counter.",
        "Seen side on, the kettle spout is directly above the open blue mug."),
    "bakery":(
        "The door is half open. One hand wraps around the silver handle, a paper bag under "
        "her other arm. She faces the street, one foot on the pavement, the other still inside.",
        "The camera is on the pavement outside, looking into the bakery."),
}


def contact(template,old,scene,seed):
    head,_,_,tail=MOMENTS[scene]
    visible,view=CONTACT[scene]
    for label,conditions in (("visible_state",[visible]),("viewpoint",[visible,view])):
        # Preserve the surrounding scene cues, including possible competing cues
        # about the street behind her. Score framing separately from contact.
        text=" ".join((head,*conditions,tail))
        yield scene_only(label,txt(template,scene,seed,prompt=text))


def camera(template, old, scene, seed):
    """Test actual text without an image, then test the same concepts during editing."""
    base = TEXT[scene]
    for name, prompt, steps, guide, neg, sched in (
        ("plain", base, 8, 1., "", "simple"),
        ("phone", PHONE+base, 8, 1., "", "simple"),
        ("objects", PHONE+base+FOCUS, 8, 1., "", "simple"),
        ("cfg", PHONE+base+FOCUS, 8, 1.2, "", "simple"),
        ("negative", PHONE+base+FOCUS, 8, 1.2, NEG, "simple"),
        ("eleven", PHONE+base+FOCUS, 11, 1.2, NEG, "simple"),
        ("beta", base, 8, 1., "", "beta"),
        ("negative_at_one", PHONE+base+FOCUS, 8, 1., NEG, "simple"),
    ):
        yield scene_only(name, txt(template, scene, seed, prompt=prompt, steps=steps,
                                  cfg=guide, negative=neg, scheduler=sched))
    g = txt(template, scene, seed, prompt=PHONE+base+FOCUS, cfg=1.2, negative=NEG)
    change(g, 15, width=1008, height=1792)
    yield scene_only("phone916", g)


def camera_edit(template, old, scene, seed):
    for name, caption, cfg, negative, mode in (
        ("plain", False, 1., "", BESIDE),
        ("objects", True, 1., "", BESIDE),
        ("cfg", True, 1.2, "", BESIDE),
        ("negative", True, 1.2, NEG, BESIDE),
        ("negative_at_one", True, 1., NEG, BESIDE),
        ("shift", True, 1.2, NEG, SHIFTED),
        ("aligned", True, 1.2, NEG, ALIGNED),
    ):
        prompt = PHONE+PHRASES[scene]+FOCUS if caption else PHRASES[scene]
        g = first(template, scene, seed, mode=mode, prompt=prompt, cfg=cfg)
        change(g, 33, prompt=negative)
        yield scene_only(name, g)


def phone_style(template, old, scene, seed):
    for name, adapter, strength in (
        ("ge", None, 0.), ("slide08", "phone", .8), ("slide15", "phone", 1.5),
        ("mobile07", "mobile", .7), ("seedra09", "seedra", .9),
        ("fame", "fame", .5), ("engine", "engine", .5), ("pair", "pair", .5),
    ):
        g = first(template, scene, seed)
        if adapter in ("phone", "mobile", "seedra"):
            change(g, 16, model=lora(g, 518, ["6",0], asset(adapter), strength))
        elif adapter:
            if adapter in ("fame", "pair"):
                change(g, 7, strength_model=strength)
            if adapter in ("engine", "pair"):
                change(g, 8, strength_model=strength)
        yield scene_only(name, g)


def verify_017(template, old, scene, seed):
    """Repeat the production first pass without LLM re-sampling across seeds."""
    p = (old/"fixed_compiled_prompt.txt").read_text() if scene == "beach" else PHRASES[scene]
    g = config_graph(template, scene, seed, p)
    yield "control", g, {"scene": ["37",0], "source": ["13",0], "identity": ["55",0]}, ()


def glasses(template, old, scene, seed):
    """Same saved scene. Only the eye description and wardrobe suffix vary.

    The seed changes the identity pass alone. Include an uncovered-eye scene
    and a pair without scene-specific hand-written clothing prompts.
    """
    from experiment import identity
    for garment in (False, True):
        for eyes in (False, True):
            g = config_graph(template, scene, seed, PHRASES[scene])
            frozen_scene(g, f"alexlab_A_{scene}_27012026.png")
            identity(g, "identity")
            crop_portrait(g)
            prompt = g["52"]["inputs"]["prompt"]
            if prompt.count(" pale clear blue eyes,") != 1:
                raise ValueError("Check the eye-colour prompt before repeating this trial")
            if not eyes:
                prompt = prompt.replace(" pale clear blue eyes,", "")
            if garment:
                prompt += " " + WARDROBE[scene]
            change(g, 52, prompt=prompt)
            tag = ("outfit" if garment else "plain") + ("_blue" if eyes else "_omit")
            yield tag, g, {"identity": ["55", 0]}, ()


def second(template, scene, seed, *, adapter="identity", preserve=1., boost=2.,
           source=None, crop=True, prompt=None, grounding=768, mode="beside (right of target)",
           **sampling):
    g = config_graph(template, scene, seed, PHRASES.get(scene,"Scene")) if scene in PHRASES else config_graph(template, None, seed, TEXT[scene])
    frozen_scene(g, source or f"alexlab_A_{scene}_{seed}.png")
    if crop:
        crop_portrait(g)
    change(g, 58, value=preserve)
    change(g, 59, value=boost)
    change(g, 51, ref_position=mode)
    change(g, 52, prompt=prompt or (SHORT_ID+" "+WARDROBE[scene]), system_prompt="",
           grounding_px=grounding)
    change(g, 53, grounding_px=grounding)
    weight={"identity": ID_LORA, "general": GENERAL, "id12": asset("id12"),
            "mix":asset("id12")}[adapter]
    model = lora(g, 501, ["10",0], weight)
    if adapter=="mix":
        model = lora(g, 503, model, ID_LORA, .05)
    change(g, 51, model=model)
    sample(g, 54, **sampling)
    return g


def adapters(template, old, scene, seed):
    """V2 model-card settings. Compare adapters and placement strength."""
    for name, adapter, preserve, boost in (
        ("doc", "identity", 1., 2.), ("doc3", "identity", 1., 3.),
        ("general", "general", 1., 2.), ("early", "id12", 1., 2.),
        ("mix", "mix", 1., 2.), ("low", "identity", 1., 1.),
        ("scene2", "identity", 2., 2.), ("scene4", "identity", 4., 2.),
    ):
        g = second(template, scene, seed, adapter=adapter, preserve=preserve, boost=boost)
        yield name, g, {"identity": ["55",0]}, ()


def single(template, old, scene, seed):
    """Single Krea pass. Scene pixels as reference one, Alex as reference two."""
    direction = ("Take a second casual photo of the adult woman from image 2 at another spot "
                 "like image 1. Keep the pose, accessories, expression and lighting from image 1. "
                 "New arrangement of furniture and different background people. ")
    for name, adapter, preserve, mode in (
        ("id_aligned", "identity", 1., "aligned (trained)"),
        ("id_weak", "identity", .3, "aligned (trained)"),
        ("id_beside", "identity", 1., "beside (right of target)"),
        ("ge_aligned", "general", 1., "aligned (trained)"),
        ("ge_weak", "general", .3, "aligned (trained)"),
        ("ge_beside", "general", 1., "beside (right of target)"),
    ):
        g = second(template, scene, seed, adapter=adapter, preserve=preserve,
                   prompt=direction + PHRASES[scene])
        g["37"]=node("ImageScale", **g["13"]["inputs"])
        change(g, 51, ref_position_a=mode)
        yield name, g, {"identity": ["55",0]}, ()


def raw(template, old, scene, seed):
    """Check the strength sweep on a fixed prompt and one image-edit treatment."""
    for name, mix, steps, guide, sampler, scheduler, edit in (
        ("turbo", None, 8, 1., "euler", "simple", False),
        ("eight", .8, 8, 1., "euler", "simple", False),
        ("twelve", .6, 12, 1., "euler", "simple", False),
        ("twelve_sde", .6, 12, 1., "er_sde", "simple", False),
        ("turbo12", None, 12, 1., "euler", "simple", False),
        ("turbo_sde", None, 12, 1., "er_sde", "simple", False),
        ("blend", .6, 16, 1.5, "euler", "beta", False),
        ("raw", 0., 52, 3.5, "euler", "simple", False),
        ("edit_turbo", None, 8, 1., "euler", "simple", True),
        ("edit_turbo12", None, 12, 1., "euler", "simple", True),
        ("edit_mix", .6, 12, 1., "euler", "simple", True),
        ("edit_sde", .6, 12, 1., "er_sde", "simple", True),
        ("edit_raw", 0., 20, 3., "euler", "simple", True),
    ):
        if edit:
            if scene not in PHRASES:
                continue
            _,p,_=observer_phrases(scene)
            g = compact_edit(first(template, scene, seed, prompt=p, steps=steps,
                                   cfg=guide, sampler=sampler, scheduler=scheduler, boost=2.))
        else:
            p=TEXT[scene].replace("A friend photographs an adult", "An adult")
            g = txt(template, scene, seed, prompt=p, steps=steps, cfg=guide,
                    sampler=sampler, scheduler=scheduler)
        if mix is not None:
            change(g, 10, unet_name=asset("raw"))
            if mix:
                model=lora(g, 505, ["10",0], asset("distill"), mix)
                change(g, 6 if edit else 36, model=model)
        yield scene_only(name, g)


SUITES = {"sample": sampler_pairs, "camera": camera, "cam_edit": camera_edit, "action": action,
          "contact": contact, "selfie":selfie,
          "unposed":unposed,"diversity":diversity,
          "snapshots":snapshots,"res_samplers":res_samplers,
          "steer":steer,"eta":eta_test,
          "ancestral": ancestral,
          "observer": observer, "reference_words": reference_words, "edit_focus": edit_focus,
          "repeat_controls": repeat_controls, "adjacent":adjacent, "singular":singular, "timing":timing,
          "channel_controls":channel_controls,"margins":margins,"caption_test":caption_test,
          "doubling":doubling,"plaza_sun":plaza_sun,
          "decode":decoder_test,
          "scene_clauses":scene_clauses,
          "setting_order":setting_order,
          "vision_only":vision_only,
          "vision_schedule":vision_schedule,
          "native_styles": native_styles, "quant": quant,
          "styles": phone_style, "verify": verify_017, "adapters": adapters,
          "single": single, "raw": raw, "glasses": glasses}
