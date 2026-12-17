"""Build a standalone, offline contact sheet from verified local study files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from collections import Counter

from runner import sha
from firstlook import write_review
from likeness import write_likeness
from briefing import write_briefing
from recap import write_recap
from impression import write_impressions

TITLES={
    "A":"Krea · 017 and the stages of an edit",
    "K":"Klein · six routes to Alex",
    "B":"Krea · wardrobe and reference crop",
    "C":"Krea · prompt and eyewear",
    "D":"Krea · framing and alignment",
    "E":"Krea · eye colour across seeds",
    "F":"Klein · light, pose and angle",
    "G":"Klein · one view or four",
    "H":"Klein · additional seeds",
    "Z":"Z-Image · texture after editing",
    "L":"Krea · phone language and CFG",
    "P":"Krea · photographer in the frame",
    "R":"Krea · edit instructions",
    "T":"Krea · smartphone style LoRAs",
    "Q":"Krea · precision",
    "U":"Krea · negative conditioning during editing",
    "TE":"Krea · phone adapters with a reference",
    "V":"Krea · repeated scenes and reference placement",
    "M":"MOSS · two-image editing",
    "OM":"Krea 2 Omni · Alex views and photo adapters",
    "CG":"Colours · six treatments on the same saved edit",
    "OR":"Krea 2 Omni · scene placement and new shots",
    "OG":"Krea 2 Omni · eyewear instructions",
    "OD":"Krea 2 Omni · direct new shot from the photo",
    "MT":"MOSS · text and phone lighting",
    "MB":"MOSS · Base and SFT at two schedules",
    "I":"Klein · light across three seeds",
    "IC":"Klein · consistency adapter and light",
    "IX":"Klein · two versions of the consistency adapter",
    "J":"Krea · a second shot at the same spot",
    "JT":"Krea · wording and duplicate subjects",
    "J2":"Krea · a second shot across locations",
    "J3":"Krea · a second shot across seeds",
    "JC":"Krea · last four steps and reference channels",
    "JM":"Krea · screenshot margin and navigation arrows",
    "JA":"Alex · new takes with local colour and lighting cues",
    "JB":"Alex · new takes across seeds",
    "J5":"Alex · the five-step reference selected for the beach and plaza",
    "JD":"Krea · captioning and scene detail",
    "JF":"Krea · omit only the focus or visitor clause",
    "JO":"Krea · subject or location first, with or without extra detail",
    "JP":"Krea · repeat the sentence comparison on other seeds",
    "VD":"Krea · five decoders from one sample",
    "TA":"New take · workflow from the browser",
    "TB":"New take · 24 GiB host RAM cap",
    "TX":"Eyewear · same generated scene with one sentence changed",
    "TP":"Plaza head direction · three Alex portraits and matching pose cues",
    "TH":"New Take Details · check glasses or read head angle",
    "TZ":"New take · separate Z-Image replay",
    "TD":"New take · alternate scene decoder and Alex",
    "TM":"New take · repeat the manual prompt",
    "JN":"Krea · duplicate foreground on the bridge",
    "JV":"Krea · wording on nine more seeds",
    "JS":"Krea · six descriptions of midday light",
    "AW":"Krea · actions and objects in everyday snapshots",
    "AX":"Krea · visible contact and viewpoint",
    "TG":"Alex · same edit with and without a direction",
    "TN":"Alex · lips, expression and portrait choice",
    "OA":"Alex · when to change attention to the portrait",
    "OB":"Alex · timing on new seeds",
    "NV":"Turbo · staircase lighting and the Night Flash adapter",
    "LU":"Fine texture · a test at posting size",
    "LW":"Fine texture · rounded brightness at posting size",
    "DP":"Depth · remake the scene from distances and words",
    "DV":"Krea · photo for appearance, depth for pose",
    "DW":"Krea · check depth again on fresh seeds",
    "DT":"Krea · limit depth to the first steps on Turbo and RAW",
    "CN":"Krea · broad colour in the initial noise with depth",
    "CO":"Krea · broad colour in the initial noise without depth",
    "DR":"Krea · edit request while reducing photo resolution",
    "DC":"Krea · edited caption while reducing photo resolution",
    "DG":"Krea · how much of the prediction should come from the photo?",
    "GC":"Krea · request an edit, change guidance timing",
    "DI":"Depth workflow · finished pictures before and after the identity pass",
    "DQ":"Depth workflow · request changes to the first scene",
    "CS":"Candid snapshots · three adapters and a trigger control",
    "SF":"A bakery selfie · asking for the angle or specifying what we can see",
    "OS":"Bakery selfies · Alex at six camera angles",
    "OT":"Bakery selfies · same control panel with Alex off",
    "OX":"Selfie perspective · portrait throughout, after two or four steps",
    "OP":"Selfie perspective · text control, portrait after one or three steps",
    "OC":"Portrait inputs · original, exact request, VAE only",
    "OI":"Portrait inputs · vision only, adapter only, plain Turbo",
    "OQ":"First step · text control, full portrait and equal mixture",
    "OY":"First step · zero, quarter and three quarters portrait",
    "OJ":"First step · repeat at full strength and test one and three eighths",
    "TV":"Shoulder views · tram platform and crossing",
    "TW":"Low views · garage and record store",
    "TC":"Who held the phone? · Alex at 25% on step one",
    "TY":"Who held the phone? · Alex at 50% on step one",
    "TS":"Daylight · ground shadows in direct sun",
    "UE":"Plaza · what changes the light on the ground?",
    "UT":"Plaza · keep the camera, let go of depth",
    "UL":"Plaza · when to describe a shadow",
    "UR":"One Take · portrait adapter weight",
    "UV":"One Take · front, smiling and turned portraits",
    "BKN":"Focus behind the subject · selfies",
    "BKH":"Focus in the room · four sofa takes and two other scenes",
    "BKW":"Focus behind the subject · wider views",
    "BKD":"Hair and background texture · light falloff",
    "BKF":"Hair and background texture · more falloff",
    "MK":"Expressions · Krea with the 4B BF16 encoder",
    "MZ":"Expressions · Z-Image Turbo",
    "MA":"Expressions · Krea with Alex",
    "MR":"Crowd · three and five steps",
    "MS":"Crowd · two and five steps",
    "MX":"Crowd · different seed and short instruction",
    "MN":"Crowd · prior duplicate subject seed",
    "MC":"Staircase · when extra people appear",
    "ML":"Staircase · adapt the selection to the rail",
    "MP":"Background · automatic visitor selection",
    "PA":"Everyday scenes · camera or a visible cue",
    "PB":"Everyday scenes · second seed",
    "EY":"Eyewear · clear, dark and uncovered eyes",
    "XP":"Portrait light · changing Alex before the edit",
    "XPC":"Portrait light · checking the colour conversion",
    "PC":"Everyday scenes · third seed",
    "PD":"Everyday scenes · lighting, objects and framing in pairs",
    "PE":"Everyday scenes · separate camera angle from position",
    "MHR":"Crowd · Alex Light on the first three frames",
    "MHX":"Crowd · Alex Light on a second set",
    "MHN":"Crowd · Alex Light on a third set",
    "MHS":"Crowd · Alex Light after two steps",
    "MGL":"Plaza · same words with and without sunglasses",
    "HB":"Hair boundary · written cues",
    "HBT":"Hair boundary · automatic cues",
    "HBK":"Hair boundary · before Light",
    "HBX":"Hair boundary · second camera seed",
    "HBN":"Hair boundary · third camera seed",
    "HBC":"Hair boundary · sunset, leaves and sofa",
    "HBP":"Hair boundary · bus, bakery and plaza",
    "MI":"Change one detail · return to the photo",
    "MIP":"Sunglasses · separate the words from the timing",
    "MIF":"Sunglasses · keep the outfit fixed",
    "MFX":"Sunglasses · last three steps",
    "KCA":"Camera LoRAs · travel scenes",
    "KCB":"Camera LoRAs · sunset, flash and room light",
    "KCC":"Staircase · visitors sentence and phone LoRA",
    "KCD":"Sunset · mention a friend or the camera",
    "GZ":"Eye direction · point at the camera or to either side",
    "GZ2":"Eye direction · second seed",
    "GB":"Eye area · full frame after the edit",
    "GB2":"Eye area · full frame on another seed",
    "MI2":"Change one detail · second seed",
    "MI3":"Change one detail · third seed",
    "MU":"New moment · return to the photo",
    "MU2":"New moment · second seed",
    "MU3":"New moment · third seed",
    "SK":"Alex · skin detail and framing under Euler",
    "SKB":"Alex · skin detail and framing under ancestral Euler",
    "OU":"One Take · the control panel with and without a request",
    "OE":"One Take · when does the scene resist a change?",
    "OH":"One Take · blank controls and a description of Alex",
    "PG":"One Take · adjust the vision and text projector",
    "OF":"One Take · first scene at different resolutions",
    "OW":"One Take · specifying the intended change",
    "LM":"During sampling · choose where to start the change",
    "LPK":"During sampling · go back to a neutral instruction",
    "LH":"During sampling · let Alex in a step earlier in part of the frame",
    "XA":"Six more compositions · One Take without a request",
    "XB":"Six more compositions · ask for the action explicitly",
    "XC":"Six more compositions · give the portrait two steps",
    "XD":"Laugh and selfies · repeat with two fresh seeds",
    "LT":"Alex and a written scene · which reference connections change the image?",
    "LD":"Alex and a written scene · vary the first step that uses the portrait",
    "LN":"Alex and a written scene · remove clothing from the portrait crop",
    "RI":"Alex and a written scene · Krea 2 ReID with isolated reference attention",
    "RX":"Scene and Alex in one render · change early guidance",
    "RY":"Scene and Alex · no manual caption, vary the handoff",
    "RZ":"Scene and Alex · two more seeds and an intermediate timing",
    "LP":"Alex adapter · attention, text fusion and feed-forward layers",
    "LQ":"Alex adapter · add the same written appearance on three scenes",
    "LSS":"Alex adapter · vary strength",
    "LUG":"Alex adapter · separate the three groups of layers",
    "ZA":"Z-Image Turbo · same three everyday actions as Krea",
    "ZX":"Z-Image Turbo · specify the contact and viewpoint",
    "ZP":"Z-Image Turbo · match the scene from a depth map",
    "VX":"One pass · a portrait and a scene at different resolutions",
    "WH":"Sunset pilot · before removing the crowd sentence",
    "WJ":"Three new photographs · written versus automatic",
    "WC":"Empty beach · does mentioning a friend create another person?",
    "WD":"At home · change the description of fur and fabric",
    "WDX":"At home · RealVisXL on the cushion and dog",
    "WDZ":"At home · Z-Image on the cushion and dog",
    "HK":"Skin detail · confounded by a moving mask",
    "HKA":"Skin detail · Light donor",
    "HZA":"Skin detail · original Z donor",
    "HTA":"Skin detail · Light plus Alex adapter",
    "HKB":"Skin detail · keep eyes untouched",
    "HZB":"Skin detail · protect eyes with stronger donor",
    "HCB":"Skin detail · previous places",
    "HTB":"Skin detail · protected with Alex adapter",
    "HEA":"Light · eyes and central features",
    "HEB":"Light · mouth and skin",
    "HEC":"Previous Z setting · eyes and central features",
    "HED":"Previous Z setting · mouth and skin",
    "HEF":"Light on earlier scenes · eyes and central features",
    "HEG":"Light on earlier scenes · mouth and skin",
    "WP":"Same new frame · expression and light in the Alex instruction",
    "WQ":"Face lighting · generic and specific directions",
    "WQE":"Light finish · expression or pose cues",
    "WQS":"Light finish · face compared with body",
    "WQM":"Sunset smile · two instructions or a different phrase",
    "LS":"Broad light · compare two corrections with Light",
    "LSA":"Broad light · change the guide pixels",
    "LSF":"Broad light · full correction",
    "LSC":"Lighting agreement · development",
    "LSD":"Lighting agreement · earlier scenes and first repeats",
    "LSE":"Lighting agreement · additional repeats",
    "LSG":"Dark details · three scenes",
    "LSH":"Dark details · earlier scenes and first repeats",
    "LSJ":"Dark details · additional repeats",
    "WZM":"Light finish · additional noise at 0.15",
    "WZP":"Z finish · one word or no text",
    "WZN":"Z finish · same wording on the second Alex edit",
    "FH":"Local light · first six pairs",
    "FR":"Local light · six more takes",
    "FW":"Local light · different wording and head turns",
    "FX":"Local light · brightness or colour separately",
    "WI":"No Z finish · change the Alex portraits",
    "WN":"No Z finish · same portraits on another edit seed",
    "WL":"Z finish · compare five strengths and a codec round trip",
    "WG":"Z finish · repeat on other Klein images",
    "WZ":"Z finish · additional noise at 0.20",
    "WZS":"Z finish · additional noise at 0.20 on other Klein images",
    "WZR":"Z finish · additional noise at 0.33",
    "WTH":"Personal model with Light · new photos",
    "WTN":"Personal model with Light · second edit seed",
    "WTO":"Personal model with Light · earlier photos",
    "WTI":"Portrait choices with Light · first edit seed",
    "WTR":"Portrait choices with Light · second edit seed",
    "WLH":"Alex portrait plus a trained adapter · three new scenes",
    "WLN":"Alex portrait plus a trained adapter · second edit seed",
    "WLO":"Alex portrait plus a trained adapter · stairs, beach and plaza",
    "WK":"Same scenes · a sentence about moving visitors",
    "WA":"Aligned opening · portrait or plain text after four or five steps",
    "WB":"Short instruction · portrait after the aligned opening",
    "VY":"One pass · the same portrait and scene with depth",
    "RK":"Reproducibility · run the original size sweep in order",
    "RL":"Reproducibility · only the full photographs in order",
    "RS":"Sampler comparison · RES, LCM and Euler with the photo encoder",
    "ET":"Eight steps · DPM++ 2M SDE noise and solver choice",
    "ST":"Steering Krea · separate blur from texture",
    "VW":"Krea · image conditioning controls on fresh seeds",
    "VE":"Krea · how much of a photo comes through the vision encoder alone?",
    "VR":"Krea · initial photo and noise with an empty prompt",
    "VL":"Krea · seven-step control without an initial photo latent",
    "UP":"Krea · UNPOSED on and off in three sampling setups",
    "SD":"Krea · seed diversity adapter during the first two steps",
    "BK":"Character adapters · Krea on an existing take",
    "BF":"Character adapters · FLUX.2 Klein on an existing take",
    "BQ":"Character adapters · Qwen 2.1 on an existing take",
    "AV":"Turbo · sunny daylight with different samplers",
    "JZ":"Alex · compare less texture on a new take",
    "S":"Preserve the scene · first mask test",
    "S2":"Preserve the scene · 8-bit mask",
    "SE":"Edge study · posting resolution",
    "SL":"Shadow exposure · original edge check",
    "SC":"Shadow exposure · colour transfer first",
    "SR":"Shadow exposure · relative colour edges",
    "SX":"Shadow exposure · relative edges with colour transfer",
    "SB":"Shadow exposure · protect bright folds",
    "SQ":"Shadow exposure · protect bright folds after colour transfer",
    "W":"Krea · partial distillation",
    "archive":"Earlier beach sweep",
}
STAGES={"source":"Reference","scene":"Scene","identity":"After identity","mask":"Edit area","texture":"After Z-Image",
        "grade":"After grading","final":"Final","post":"Post size","roundtrip":"Codec only"}
PRIORITY=("identity","scene","final","post","grade","source")


def first_view(outputs):
    """A local identity edit can be a square intermediate crop.

    The full image with that crop woven back in is saved under final. Preserve
    the original comparison stage in groups that test ungraded full frames.
    """
    if "off" in outputs and "post" in outputs:
        return "post"
    if "mask" in outputs and "final" in outputs:
        return "final"
    return next((s for s in PRIORITY if s in outputs),next(iter(outputs)))


STAGES.update(wan="Wan 2.1",hd="HD VAE",real="Real VAE",fix="Texture Fix")
STAGES.update(depth="Estimated depth",scaled="Crop for depth")
STAGES.update(off="Local edit without Z")
STAGES.update(skin="Skin detail before reinsertion")
STAGES.update(outline="Fixed head mask")
STAGES.update(portrait="Native edit without Z")
LABELS={"id_no_eye":"Omit eye colour","outfit_blue":"Name the eye colour",
        "plain":"Scene only","phone":"Phone","objects":"Phone + depth cues",
        "visible_state":"Describe the contact","viewpoint":"Contact and viewpoint",
        "action":"Describe the action","visible":"No direction cue","nose":"Direction cue",
        "lips":"Describe the mouth","lips_smile":"Describe the mouth · smiling portrait",
        "e8":"Euler · simple · 8","b8":"Euler · beta · 8","l8":"LCM · simple · 8",
        "a8":"Euler ancestral · simple · 8","ab8":"Euler ancestral · beta · 8",
        "ab14":"Euler ancestral · beta · 14","tag":"Beta 8 · trigger alone",
        "night08":"Beta 8 · Night Flash 0.8",
        "clean":"No added variation","white":"Independent · 1.25","neighbours":"Correlated · 1.25",
        "dim":"Dim room · 1.25","dim_two":"Dim room · 2","white_heavy":"Independent · 4.5",
        "cfg":"Depth cues · CFG 1.2","negative":"CFG 1.2 + negative",
        "negative_at_one":"CFG 1 + negative","named_with":"Friend in both clauses",
        "named_without":"Friend in scene only","unnamed_with":"Friend in opening only",
        "unnamed_without":"No friend named","neutral":"Subject as actor","named":"Friend as actor",
        "no_friend":"Phone · no friend","no_device":"Ordinary snapshot",
        "fp_fp":"FP8 + FP8 encoder","fp_bf":"FP8 + BF16 encoder",
        "bf_bf":"BF16 + BF16 encoder","bf_fp":"BF16 + FP8 encoder",
        "outfit_omit":"Omit eye colour","repeat":"Replay","id_repeat":"Full portrait",
        "control":"017 control","ge_crop":"General · cropped","ge_crop_explicit":"General · crop + outfit",
        "id_crop":"Identity · cropped","id_explicit":"Identity · outfit","id_crop_explicit":"Identity · crop + outfit",
        "aligned_low":"Aligned 0.2","aligned1":"Aligned 1","aligned2":"Aligned 2","shifted":"75% overlap",
        "beside2":"Beside 2","beside6":"Beside 6","roles":"Explicit image roles","short":"Conditional glasses",
        "light":"Describe the light","left":"Left portrait","right":"Right portrait","single":"One enlarged view",
        "finish":"Edit template","reversed":"Reversed picture order","community":"Alternative schedule",
        "implicit":"No glasses instruction","grid":"Four views","grid_simple":"Four views · Simple",
        "grid_label":"Four views · short text","one_label":"One view · short text",
        "second_crop":"Krea + Klein · crop","second_full":"Krea + Klein · full",
        "z33":"Realism · 0.33","z22":"Realism · 0.22","z15":"Realism · 0.15",
        "z33blank":"No prompt · 0.33","z33phone":"Phone · 0.33","z33inner":"Inner prompt · 0.33",
        "direct":"Direct","direct_two":"Direct · two views","restage":"Text and portrait",
        "same4":"Split control · 4 + 4","text2":"Text after step 2","text4":"Text after step 4",
        "text3":"Text after step 3","text5":"Text after step 5",
        "soft75":"Isolated edges · 0.75","soft95":"Isolated edges · 0.95",
        "soft120":"Isolated edges · 1.20","global":"Global softening · 0.75",
        "text6":"Text after step 6","weak4":"Weaken after step 4","beside4":"Beside after step 4",
        "beside_first4":"Align after step 4","tiny":"Aligned · 0.015","half":"Aligned · 0.5",
        "one":"Aligned · 1","tenth":"Aligned · 0.1","no_clause":"Omit second shot text",
        "soft256":"VAE input · 256 px","soft128":"VAE input · 128 px","soft64":"VAE input · 64 px",
        "flash":"Flash only","both":"Flash and window","neither":"No light clause",
        "plain_light":"No adapter · light prompt","plain_short":"No adapter · no light clause",
        "lcs05_light":"LCS 0.5 · light prompt","lcs05_short":"LCS 0.5 · no light clause",
        "lcs10_light":"LCS 1 · light prompt","lcs10_short":"LCS 1 · no light clause",
        "window":"Window only","available":"Ambient light","brief":"Short instruction",
        "trained":"Trained LoRA","id_smile":"Smile portrait","clean_stack":"General Edit only"}
SCENES=["beach","stairs","plaza","bakery","shop","empty","kitchen","bus",
        "boarding","laugh","door","fruit","shoulder","up","selfie","counter","aisle",
        "diner","platform","steps","platformside","crossing","parking","recordstore",
        "courtyard","marina","cafe","sunset","leaves","sofa","hallway","laundry","booth"]


def label(name,batch=None):
    if batch=="EY":
        return {"open":"No eyewear instruction","clear":"Clear lenses","dark":"Sunglasses"}[name]
    if batch in ("XP","XPC"):
        return {"native":"Original","half":"Half the light","quarter":"A quarter of the light",
                "roundtrip":"Unchanged after colour conversion"}[name]
    if batch=="ML":
        return {"same":"Five steps","boxes":"Visitor boxes","tight":"Tight oval",
                "window":"Smaller box","extended":"Larger oval",
                "protect":"Protect the two rail sections"}[name]
    if batch=="MP":
        return {"narrow":"Add 1 cell","normal":"Add 3 cells","wide":"Add 7 cells"}[name]
    if batch=="PE":
        return {"position":"Put her right of centre","roll":"Tilt slightly",
                "upright":"Describe a nearly vertical edge"}[name]
    if batch in ("PA","PB","PC","PD"):
        return {"bare":"Scene alone","mobile":"Smartphone","light":"Lighting",
                "marks":"Used objects","tilt":"Framing","all":"Light, objects and framing",
                "lit_marks":"Light and objects","lit_tilt":"Light and framing",
                "marks_tilt":"Objects and framing"}[name]
    if batch=="MC":
        version,words=name.split("_")
        return ({"close":"Five steps","visitors":"Release earlier"}[version]+" · "+
                {"second":"A second photograph","moment":"A moment later",
                 "quiet":"Omit the visitor sentence"}[words])
    if batch in ("HB","HBT","HBK","HBC","HBP","HBX","HBN"):
        version,setting=name.rsplit("_",1)
        place={"close":"Five steps","visitors":"New visitors",
               "plain":"Light","lips":"Before Light"}[version.split("_")[0]]
        method={"original":"Original mask","near":"Strict mask","guard":"Checked mask"}[setting]
        return place+" · "+method
    if batch=="MGL":
        frame,caption,cue=name.split("_")
        return " · ".join([{"close":"Five steps","visitors":"New visitors"}[frame],
                          {"bag":"Bag caption","watch":"Watch caption"}[caption],
                          {"off":"Unspecified","on":"Name sunglasses"}[cue]])
    if batch in ("KCC","KCD"):
        model, cue = name.split("_")
        if batch=="KCD":
            return ({"base":"No camera LoRA", "phone16":"Phone · 1.6", "tail":"Phone at end"}[model]
                    + (" · back to her friend" if cue=="with" else " · back to the camera"))
        return ({"base":"No camera LoRA", "phone16":"Phone · 1.6", "tail":"Phone at end"}[model]
                + (" · visitors sentence" if cue=="with" else " · no visitors sentence"))
    if batch in ("KCA","KCB"):
        return {"base":"No camera LoRA", "phone12":"Phone · 1.2",
                "phone16":"Phone · 1.6", "canon":"Canon · 1.0",
                "pair":"Phone and Canon", "tail":"Phone · 1.6 after guide"}[name]
    if batch=="MFX":
        return {"all":"All three active", "stop":"Text alone",
                "latent":"General Edit and aligned image", "grounded":"General Edit and vision",
                "adapter":"Only General Edit", "vision":"Vision without General Edit"}[name]
    if batch in ("MIP","MIF"):
        wording,place=name.split("_")
        return ({"short":"Short request","long":"Full description",
                 "visible":"Visible eyes","remove":"Remove glasses"}[wording]+" · "+
                {"all":"All eight","pause":"Skip step 3","stop":"First five"}[place])
    if batch in ("GZ","GZ2","GB","GB2"):
        return {"roundtrip":"Resize only", "direct":"Ask for eye contact", "target":"Centre dot alone",
                "soft":"Centre · 0.5", "full":"Centre · 1.0",
                "left":"Screen left · 1.0", "right":"Screen right · 1.0"}[name]
    if batch in ("MI","MI2","MI3","MU","MU2","MU3"):
        return {"instruction":"Photo with request throughout",
                "caption":"Photo with description throughout",
                "stop":"Photo for first five only",
                "return":"Description · skip photo step 3",
                "switch":"Request · text alone on step 3",
                "long":"Description · skip photo steps 3–5"}[name]
    if batch in ("MHR","MHX","MHN","MHS"):
        version,words=name.split("_")
        return ({"close":"Five steps","visitors":"Change visitors"}[version]+
                " · "+{"short":"fixed words","auto":"automatic description"}[words])
    if batch in ("MR","MS","MX","MN"):
        return {"free":"Short guidance","split":"Short with extra step boundary",
                "close":"Five steps throughout","subject":"Five steps on main subject",
                "margin":"Subject with extra space","visitors":"Release the visitors earlier"}[name]
    if batch in ("WDX","WDZ"):
        from room_detail import VERSIONS
        low,mid,high=VERSIONS[batch]
        return {"codec":"Codec alone","low":f"Light · {low}","mid":f"Medium · {mid}",
                "high":f"High · {high}","words":f"Fur prompt · {mid}",
                "empty":f"Blank text · {mid}"}[name]
    if batch=="WD":
        phase,focus=name.split("_")
        return ({"still":"Short description","omit":"No pet words","texture":"Fur and fabric"}[phase]+
                {"base":" · original focus","phone":" · less detail behind"}[focus])
    if batch=="WC":
        view,suffix=name.split("_")
        return view.title()+" · "+{"brief":"description only","moment":"a moment later",
                                  "crowd":"also move other visitors"}[suffix]
    if batch=="WP":
        return {"original":"Replay","one":"First change","two":"Second change"}[name]
    if batch in ("WI","WN","WTI","WTR"):
        return {"front":"Neutral front","angle":"Three-quarter alone","smile":"Front smile",
                "repeat":"Two copies of the front","close":"Front and tighter crop",
                "second":"Front and three-quarter"}[name]
    if batch in ("WLO","WLH","WLN","WTO","WTH","WTN"):
        return {"plain":"Portrait","name":"Portrait and trigger",
                "light":"0.35","light_name":"0.35 with trigger",
                "standard":"0.70","standard_name":"0.70 with trigger"}[name]
    if batch in ("HEA","HEB","HEC","HED","HEF","HEG"):
        if name in ("off","all"):
            return {"off":"Alex before the finish","all":"Full finish"}[name]
        region={"middle":"eyes, nose and lips","mouth":"mouth","skin":"skin",
                "eyes":"eyes"}[name.removeprefix("keep_")]
        return "Finish except "+region if name.startswith("keep_") else "Finish only on "+region
    if batch in ("HK","HKA","HZA","HTA","HKB","HZB","HCB","HTB"):
        return {"off":"Unchanged","reduce":"Lower contrast","increase":"More contrast",
                "fine":"Fine detail","middle":"Middle frequencies","detail":"Fine and middle"}[name]
    if batch in ("LS","LSA","LSF","LSC","LSD","LSE","LSG","LSH","LSJ"):
        return {"off":"Unchanged edit","old":"Lighting slope on skin only",
                "cautious":"Check bright and dark areas before applying",
                "rolloff":"Protect dark areas","linear":"Scale linear light",
                "grid":"Same coordinates","aligned":"Aligned face pixels",
                "shared":"Only comparable skin as guide"}[name]
    if batch=="WQM":
        return {"zero":"Gentle smile only","quarter":"One quarter of the cue",
                "half":"Half the cue","high":"Three quarters of the cue","all":"Full cue",
                "barely":"A glimpse of front teeth","sliver":"Almost closed lips",
                "relaxed":"Relaxed eyes and cheeks","parted":"Lips slightly parted"}[name]
    if batch in ("WQ","WQE","WQS"):
        return {"plain":"Earlier instruction","image":"Lighting from first image",
                "shadows":"Local shadow or flash","feature":"One visible feature",
                "both":"Feature and light","region":"Describe two regions",
                "together":"Feature and two regions"}[name]
    if batch in ("WZP","WZN"):
        return ("Empty" if name.startswith("empty") else "Realism")+" · 0."+name[-2:]
    if batch in ("WZ","WZR","WZS","WZM"):
        return {"stock":"Standard sampler","custom":"Separate schedule · same settings",
                "half_noise":"Half extra noise","no_noise":"No extra noise",
                "zero_eta":"Eta zero","euler":"Euler"}[name]
    if batch in ("WL","WG"):
        return {"codec":"One VAE round trip","mild":"5 steps · 0.15","low":"5 steps · 0.20",
                "medium":"5 steps · 0.25","long":"9 steps · 0.25","old":"5 steps · 0.33"}[name]
    if batch in ("FH","FR","FW","FX"):
        return {"off":"Unchanged","even":"Even adjustment","direction":"Match light direction",
                "exposure":"Brightness only","colour":"Tint only","high":"Both at full strength"}[name]
    if batch in ("WH","WJ","WK"):
        kind={"written":"Written","auto":"Automatic","crowd":"With crowd sentence"}[name[:-1]]
        return kind+" · "+name[-1]+" scene steps"
    if batch in ("WA","WB"):
        tail={"text":"Text", "alex":"Portrait", "pair":"Portrait and scene"}[name[:-1]]
        return tail+" after step "+name[-1]
    if batch in ("UE","UL","UR","UV","UT"):
        return {"colour":"Photo, depth off","half":"Photo, depth 0.5",
                "scene":"Photo, depth 1.0","break3":"Same, split at step 3",
                "alex":"One Take · Alex at step 4","direction":"With shadow direction",
                "first":"Direction · first three","last":"Direction · last five",
                "early_tone":"Tile colour · first three","late_tone":"Tile colour · last five",
                "joint":"Direction and colour · both","joint_tone":"Tile colour · both",
                "weak":"Portrait weight 0.5","strong":"Portrait weight 1.5",
                "smile":"Front, smiling","angle":"Three-quarter portrait",
                "image_only":"No depth in opening","one":"Depth · first step",
                "two":"Depth · first two","split_one":"Depth · all three, split at 1",
                "split_two":"Depth · all three, split at 2"}[name]
    if batch in ("TV","TW"):
        return {"zero":"First step 0%","quarter":"First step 25%","half":"First step 50%"}[name]
    if batch in ("TC","TY"):
        return {"plain":"Selfie","friend":"A friend takes it","arm":"Selfie · extended arm"}[name]
    if batch=="TS":
        return {"short":"Sun from the left","linked":"Also link shadow to shoes"}[name]
    if batch in ("BKD","BKF"):
        return {"same":"Depth only","hair":"Keep loose hair","texture":"Keep hair and some texture"}[name]
    if batch in ("BKN","BKW","BKH"):
        return {"off":"Unchanged","light":"Lighter falloff","more":"Stronger falloff"}[name]
    if batch in ("MA","MK","MZ"):
        return {"visible":"Visible mouth and eye details","named":"Name the action"}[name]
    if batch in ("OX","OP","OC","OI","OQ","OY","OJ"):
        place,action=name.split("_")
        return ({"ceiling":"View from below","twist":"Over the shoulder"}[place]+" · "+
                {"repeat":"Alex throughout","two":"After 2","four":"After 4","text":"No Alex",
                 "one":"After 1","three":"After 3","standard":"Alex as usual",
                 "direct":"Both inputs, plain words","latent":"VAE only",
                 "plain":"No portrait","zero":"First step 0%","quarter":"First step 25%",
                 "eighth":"First step 12.5%","threeeighths":"First step 37.5%",
                 "half":"First step 50%","most":"First step 75%","full":"First step 100%",
                 "vision":"Vision only","patch":"Adapter only","bare":"Plain Turbo"}[action])
    if batch=="PG":
        return {"full":"Normal gain","open2":"Opening ×2","open6":"Opening ×6",
                "end6":"Later ×6","both6":"All steps ×6","both11":"All steps ×11"}[name]
    if batch=="XC":
        return {"continuous":"Alex for steps 4–8","early":"Alex for steps 4–5",
                "last":"Alex for steps 7–8"}[name]
    if batch in ("XA","XB","XD"):
        return {"scene":"Scene without Alex","both2":"Alex after two steps",
                "both3":"Alex after three steps","late":"Describe action after step 3",
                "joint":"Describe action throughout"}[name]
    if batch in ("LM","LH","LPK"):
        return {"zero":"Leave the opening intact","all":"Entire opening",
                "small":"Target only","room":"Wider target","half":"Entire opening · 50%",
                "delay":"Target after step 1","reverse":"Outside target only"}[name]
    if batch in ("SK","SKB"):
        return {"bare":"No added detail","word":"Trigger only","strong":"RealSkin 1",
                "strong_word":"RealSkin 1 with trigger","light":"RealSkin 0.75",
                "light_word":"RealSkin 0.75 with trigger"}[name]
    if batch in ("OH","OE"):
        return {"full":"Standard resolution","early":"256 px opening","late":"256 px later",
                "small":"256 px both","tiny":"128 px both","first_only":"Photo at opening only",
                "word":"Describe hair","word_small":"Describe hair · 256 px both"}[name]
    if batch=="OU":
        return {"blank":"Default settings","disabled":"Alex off","edit":"With request"}[name]
    if batch in ("RY","RZ"):
        if name.startswith("both") and name[-1] in "12346":
            n=int(name[-1])
            return f"Scene × {n} then Alex and scene × {8-n}"
        return {"plain":"Drop the scene from the late prompt","repeat":"Scene throughout"}[name]
    if batch=="ST":
        return {"plain":"Control","clear":"Blur −0.30","soft":"Blur +0.30",
                "texture":"Detail +0.30","quiet":"Detail −0.30",
                "late":"Blur −0.30 · final two steps"}[name]
    if batch=="ET":
        return {"euler":"Euler control","zero":"Midpoint · eta 0","quarter":"Midpoint · eta 0.25",
                "half":"Midpoint · eta 0.5","one":"Midpoint · eta 1",
                "heun_half":"Heun · eta 0.5"}[name]
    if batch=="ZP":
        return {"text":"Text only","light":"Depth at 0.5","normal":"Depth at 1.0",
                "touch":"Specify body position","colours":"Specify position and light",
                "early":"Stop depth at 0.55"}[name]
    if batch=="RI":
        return {"head":"ReID · head and hair",
                "whole":"ReID · whole portrait",
                "weak":"ReID · weight 0.7",
                "fp8":"ReID · FP8 checkpoint",
                "compact":"ReID · tighter head crop",
                "solo":"ReID · specify the same woman"}[name]
    if batch in ("LD","LN"):
        prefix = "Head crop" if batch=="LN" else "Whole portrait"
        return {"same2":prefix+" throughout",
                "whole2":"Whole portrait after step 2",
                "text1":prefix+" after step 1",
                "text2":prefix+" after step 2",
                "text4":prefix+" after step 4",
                "named2":prefix+" after step 2 · single subject wording",
                "no_photo":"Written scene only"}[name]
    if name.startswith("tb_"):
        return {"tb_replay_omit":"Keep accessories · automatic wording",
                "tb_explicit":"Keep accessories · name the sunglasses"}.get(
                    name,name.replace("_"," ").capitalize())
    return LABELS.get(name,name.replace("_"," ").capitalize())


def has_source(row):
    """Only show a common scene if that photograph actually informed this case."""
    batch=row["batch"]
    if batch in ("BKN","BKW","BKD","BKF","BKH"):
        return False
    if batch in ("OU","OH","OE","OW","OF","LM","LH","LPK","PG"):
        return row["scene"] in ("plaza","stairs","beach")
    if batch=="ZP":
        return row["variant"]!="text"
    if batch=="RX":
        return row["variant"] not in ("all","words")
    if batch in ("RY","RZ","GC","ET","ST","UE","UL","UR","UV","UT"):
        return True
    if batch in ("VX","VY","RK","RH","RL","WA","WB","MR","MS","MX","MN",
                 "MHR","MHX","MHN","MHS","MGL","MI","MI2","MI3","MU","MU2","MU3",
                 "HB","HBT","HBK","HBC","HBX","HBN","MC","ML","MP","GZ","GZ2","MIP","MIF",
                 "KCA","KCB","KCC","KCD","MFX"):
        return True
    if batch in ("TG","TN","OA","OB"):
        return row["scene"]=="plaza"
    if batch=="JC":
        return row["variant"]!="text_only"
    if batch in ("DP","DV","DW","DT","CN","CO","DR","DC","DG","VR","VL","VW","RS"):
        if batch in ("DR","DC","DG"):
            return True
        return row["variant"]!="words"
    if batch in ("TA","TB","TZ","TD","TM","TX","TP","TH","LU","LW","DI","DQ"):
        return row["scene"]!="bakery"
    if batch in ("JM","OM","OR","OG","OD","CG","JV","JS","JF","JO","JP","VD","SL","SC","SR","SX","SB","SQ","BK","BF","BQ","VE"):
        return True
    if batch=="K":
        return row["variant"]!="restage"
    if batch in ("W","TE","T"):
        return row["variant"].startswith("edit_")
    return batch in ("A","B","C","D","E","F","G","H","Z","R","V","M","I",
                     "J","JT","J2","J3","JA","JB","J5","JD","JZ","JN","U","S","S2","SE","IC","IX")


def repeat_hint(r):
    n=int(r.get("match_tiles") or 0)
    if n<5:
        return False
    score=float(r["best"])
    aligned=abs(int(r["offset_y"]))<=5 and score>=.85
    # A full-height repeated figure can be a few pixels above or below the first.
    # Exploratory second rule prompted by the first J/beside trial, not validated.
    long=n>=8 and int(r["y_span"])>180 and score>=.90
    return aligned or long


def inside(root,value):
    p=root/value
    if not p.resolve().is_relative_to(root.resolve()) or not p.is_file():
        raise ValueError(f"Bad path {value}")
    return p


def peek(root,rel,size,cache):
    path=inside(root,rel)
    if path.suffix.lower() not in (".png",".jpg",".webp"):
        raise ValueError(path)
    thumb=cache/(hashlib.sha256((rel+str(size)+str(path.stat().st_mtime_ns)).encode()).hexdigest()[:26]+".jpg")
    if not thumb.is_file():
        subprocess.run(["magick",str(path),"-thumbnail",f"{size}x{2*size}>","-strip",
                        "-sampling-factor","4:4:4","-quality","87",str(thumb)],check=True)
    return thumb.relative_to(root).as_posix()


def read_metrics(root):
    """Keep record dimensions and measurements from separate diagnostic passes."""
    metrics={}
    for csvfile in sorted(root.glob("*.csv"),key=lambda f:f.stat().st_mtime_ns):
        with csvfile.open() as inp:
            for r in csv.DictReader(inp):
                if r.get("path") and r.get("batch"):
                    metrics.setdefault(r["path"],{}).update({k:v for k,v in r.items() if v})
    return metrics


def skipped_adjustment(suite,text):
    # Metadata also varies when an adjustment declined to change any pixels.
    # The explicit Off variant is a valid control and must stay in the deck.
    nodes=(("15","face_light_"),("16","contrast_"),("15","lighting"),("14","face_region"))
    return any(msg.startswith("Unchanged.") for name,group in nodes
               if suite.startswith(group) for msg in text.get(name,[]))


def assemble(root,batches,size=350):
    cache=root/"review"/"thumbs"
    cache.mkdir(parents=True,exist_ok=True)
    if shutil.which("magick") is None:
        raise RuntimeError("ImageMagick 7 is needed to prepare the offline previews.")
    metrics=read_metrics(root)
    data=[]
    for batch in batches:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",batch):
            raise ValueError(batch)
        start=len(data)
        if batch=="archive":
            for path,r in metrics.items():
                if r["batch"]!="archive":
                    continue
                settings={k:r[k] for k in ("sampler","scheduler","steps","cfg","mode","alex",
                                            "general","fame","engine","fourth","color") if k in r}
                data.append(dict(batch=batch,scene=r["scene"],seed=r["seed"],variant=r["variant"],
                                 label=label(r["variant"]),params=settings,outputs={"final":path}))
        else:
            for file in sorted((root/batch).glob("*/result.json")):
                obj=json.loads(file.read_text())
                if obj.get("status")!="success" or not obj.get("files"):
                    raise ValueError(file)
                graph_path=file.parent/"prompt.json"
                graph=json.loads(graph_path.read_text())
                if hashlib.sha256(json.dumps(graph,sort_keys=True,allow_nan=False).encode()).hexdigest()!=obj["graph_sha256"]:
                    raise ValueError(f"Graph changed in {file.parent}")
                params=obj["params"]
                outputs={}
                for stage,item in obj["files"].items():
                    f=inside(file.parent,item["file"])
                    if sha(f)!=item["sha256"]:
                        raise ValueError(f"Changed image at {f}")
                    outputs[stage]=f.relative_to(root).as_posix()
                data.append(dict(batch=batch,scene=params["scene"],seed=str(params["seed"]),
                                 variant=params["variant"],label=label(params["variant"],batch),outputs=outputs,
                                 source_digest=params.get("photo_sha256"),
                                 unchanged=skipped_adjustment(str(params["suite"]),obj.get("text",{})),
                                 graph=graph_path.relative_to(root).as_posix(),
                                 digests={k:v["sha256"] for k,v in obj["files"].items()},
                                 seconds=round(obj["seconds"],1),suite=params["suite"]))
        if len(data)==start:
            raise ValueError("No complete cases for "+batch)
    # Stress cases are generated compositions. Resolve them by file hash in
    # this verified collection. Scene names and filenames alone are ambiguous.
    by_digest={r["digests"]["scene"]:r["outputs"]["scene"] for r in data
               if "scene" in r.get("digests",{})}
    for row in data:
        target=row.pop("source_digest",None)
        if row["batch"] in ("XA","XB","XC","XD") and target in by_digest:
            row["original"]=by_digest[target]
        row["default"]=first_view(row["outputs"])
        if row.get("suite")=="action" and row["variant"]=="objects":
            row["label"]="Objects only"
        if row["batch"] in ("VE","VW") and row["variant"]=="short":
            row["label"]="Photo with a short instruction"
        row["previews"]={}
        row["info"]={}
        for stage,path in row["outputs"].items():
            row["previews"][stage]=peek(root,path,size,cache)
            r=metrics.get(path,{})
            row["info"][stage]={k:r[k] for k in ("width","height","side_ratio","face_luma",
                                                 "alex_reserve","dark_pct","light_pct","match_tiles","large_faces",
                                                 "offset_x","offset_y","best","y_span") if r.get(k)}
            row["info"][stage]["repetition"]=repeat_hint(r)
        key="/".join([row["batch"],row["scene"],row["seed"],row["variant"]])
        row["id"]=hashlib.sha256(key.encode()).hexdigest()[:10]
    if len({r["id"] for r in data})!=len(data):
        raise ValueError("Duplicate cases")
    # Z's own "source" output is the Klein frame. Keep the actual initial photo
    # a distinct pointer, without counting one extra saved file for every case.
    originals={r["scene"]:r["outputs"]["source"] for r in data if r["batch"]=="A"
               and r["variant"]=="control" and r["seed"]=="27012026" and "source" in r["outputs"]}
    for r in data:
        if r["batch"] in ("SL","SC","SR","SX","SB","SQ","CG") and r["variant"]=="neutral":
            r["label"]="No extra adjustment"
        if r["batch"]=="JS" and r["variant"]=="phone":
            r["label"]="Phone lifts dark areas"
        if r["batch"] in ("FH","FR","FW","FX","WI","WN","WL","WG","WLH","WLN","WLO","WZ","WZR","WZS","WTI","WTR","WTO","WTH","WTN","WDX","WDZ","WQ","WQE","WQS","WQM","WZP","WZN","WZM","LS","LSA","LSF","LSC","LSD","LSE","LSG","LSH","LSJ"):
            r["original"]=r["outputs"]["scene"]
            r["default"]="post"
        elif r["batch"] in ("HK","HKA","HZA","HTA","HKB","HZB","HCB","HTB",
                             "HEA","HEB","HEC","HED","HEF","HEG"):
            r["original"]=r["outputs"]["off"]
            r["default"]="post"
        elif r["batch"]=="WP":
            r["original"]=r["outputs"]["scene"]
            if r["variant"]!="original":
                r["label"]={"sunset":["Keep smile","Describe cheeks and lips"],
                            "leaves":["Remove red light","Also remove warm flash"],
                            "sofa":["Soft room light","Hair and eyelid shadow"]
                            }[r["scene"]][int(r["variant"]=="two")]
        elif r["batch"] in ("GB","GB2"):
            r["original"]=r["outputs"]["source"]
            r["default"]="post"
        elif r["batch"] in ("GZ","GZ2"):
            r["original"]=r["outputs"]["source"]
            r["default"]="scene"
        elif r["batch"] in ("XP","XPC"):
            r["original"]=r["outputs"]["scene"]
            r["default"]="post"
        elif r["batch"] in ("JM","WH","WJ","WK","WC","WD"):
            r["original"]=r["outputs"]["source"]
        elif has_source(r) and r["scene"] in originals:
            r["original"]=originals[r["scene"]]
        if r["batch"]=="V" and r["variant"]=="half":
            r["label"]="Half overlap"
        if r["batch"]=="R" and r["variant"]=="short":
            r["label"]="Clothing only"
    data.sort(key=lambda r:(batches.index(r["batch"]), SCENES.index(r["scene"]) if r["scene"] in SCENES else 100,
                            r["seed"]!="27012026",r["seed"],r["variant"]))
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--size",type=int,default=350)
    args=parser.parse_args()
    root=args.root.resolve()
    data=assemble(root,args.batches,args.size)
    print("First look pairs",write_review(root,data))
    identities=write_likeness(root,data)
    print("Alex comparisons",identities)
    count=write_briefing(root,data)
    print("Field notes",count)
    review=write_impressions(root,data)
    print("First impressions",review)
    overview=write_recap(root,data,review)
    for row in data:
        row.pop("digests",None)
    payload=json.dumps(dict(items=data,titles=TITLES,stages=STAGES,library=(root/"library/index.html").exists()),
                       ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    html=Path(__file__).with_name("gallery.html").read_text().replace("/*DATA*/null",payload)
    html=html.replace("<!--EVIDENCE-->",(
        ('<a href="start.html">Start here</a>' if overview else '')+
        ('<a href="findings.html">Field notes</a>' if count else '')+
        ('<a href="likeness.html">Alex likeness</a>' if identities else '')))
    target=root/"index.html"
    if target.exists() and "alexlab-gallery" not in target.read_text():
        raise FileExistsError(target)
    target.with_suffix(".tmp").write_text(html)
    target.with_suffix(".tmp").replace(target)
    print(target,len(data),Counter(x["batch"] for x in data))


if __name__=="__main__":
    main()
