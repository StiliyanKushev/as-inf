"""Build a private queue of matched comparisons from the verified gallery records."""
import hashlib
import json
from pathlib import Path
import tempfile


# A comparison is two (batch, variant) choices at the same scene, seed
# and stage. Batches that aren't available produce no pairs. No image
# metrics, outcome ratings or selections by seed enter the assignment.
CONTRASTS = (
    *((label,"scene","MFX",a,"MFX",b) for label,a,b in (
          ("Sunglasses · keep just the LoRA","stop","adapter"),
          ("Sunglasses · aligned tokens with vision","grounded","all"),
          ("Sunglasses · aligned tokens without vision","adapter","latent"),
          ("Sunglasses · vision with aligned tokens","latent","all"),
          ("Sunglasses · vision with only the LoRA","adapter","grounded"),
          ("Sunglasses · vision on the base model","stop","vision"),
          ("Sunglasses · LoRA with vision","vision","grounded"))),
    *((label,"scene",group,a,group,b)
      for group in ("KCA","KCB")
      for label,a,b in (
          ("Camera · phone adapter","base","phone16"),
          ("Camera · with or without the stronger setting","phone12","phone16"),
          ("Camera · after the reference only","phone16","tail"),
          ("Camera · phone or DSLR","phone16","canon"),
          ("Camera · both adapters or none","base","pair"))),
    *((label,"post",group,a,group,b)
      for group in ("GB","GB2")
      for label,a,b in (
          ("Eye contact · full photo","roundtrip","full"),
          ("Eye contact · subtle change","soft","full"))),
    *((label,"scene",group,a,group,b)
      for group in ("GZ","GZ2")
      for label,a,b in (
          ("Eye contact · plain request or direction control","direct","full"),
          ("Eye contact · centre target with and without the adapter","target","full"),
          ("Eye contact · strength","soft","full"),
          ("Iris direction · opposite controls","left","right"))),
    *((label,"scene","MIF",a,"MIF",b) for label,a,b in (
          ("Sunglasses · name the edit","visible_all","remove_all"),
          ("Sunglasses · skip one step","remove_all","remove_pause"),
          ("Sunglasses · release after five steps","remove_all","remove_stop"))),
    *((label,"post","XP","native","XP",b) for label,b in (
          ("Exposure of the Alex portrait · one stop","half"),
          ("Exposure of the Alex portrait · two stops","quarter"))),
    *((label,"scene",batch,a,batch,b)
      for batch in ("MI","MU","MI2","MU2","MI3","MU3")
      for label,a,b in (
          ("Reference · request or description","instruction","caption"),
          ("Reference · skip one step","caption","return"),
          ("Reference · skip three steps","caption","long"),
          ("Reference · early or late break","stop","long"))),
    *((label,"scene",a,v,b,w) for label,a,v,b,w in (
          ("Light and depth","UE","colour","UE","scene"),
          ("Depth strength","UE","half","UE","scene"),
          ("Lighting and identity","UE","break3","UE","alex"),
          ("Direction of the light","UE","alex","UE","direction"),
          ("Without depth","UT","image_only","UT","alex"),
          ("Depth for one step","UT","one","UT","split_one"),
          ("Depth for two steps","UT","two","UT","split_two"),
          ("When to describe the direction","UL","first","UL","last"),
          ("When to describe the tile","UL","early_tone","UL","late_tone"),
          ("Ground detail","UE","alex","UL","joint"),
          ("Lighter identity weight","UR","alex","UR","weak"),
          ("Stronger identity weight","UR","alex","UR","strong"),
          ("Smile reference","UV","alex","UV","smile"),
          ("Portrait view","UV","alex","UV","angle"))),
    *((label+" · first step","scene",b,a,b,v)
      for label,b in (("Turn","TV"),("Below","TW"))
      for a,v in (("zero","quarter"),("quarter","half"))),
    ("Pavement shadow","scene","TS","short","TS","linked"),
    *((label+" · viewpoint","post",b,"friend",b,"arm")
      for label,b in (("25%","TC"),("50%","TY"))),
    *((label+" · turn","post","TC",v,"TY",v)
      for label,v in (("Friend","friend"),("Selfie","arm"))),
    *((label+" · hair and texture","post",b,a,b,v)
      for label,b in (("Light","BKD"),("More","BKF"))
      for a,v in (("same","hair"),("hair","texture"))),
    *((label+" · focus behind subject","post",b,a,b,v)
      for label,b in (("Close","BKN"),("Wide","BKW"),("Room","BKH"))
      for a,v in (("off","light"),("light","more"))),
    *((label+" · "+shot,"scene",a,shot+"_"+v,b,shot+"_"+other)
      for shot in ("ceiling","twist") for label,a,v,b,other in (
          ("Omit the identity instruction","OC","standard","OC","direct"),
          ("All or half of the first portrait step","OQ","full","OQ","half"),
          ("No portrait or half of the first step","OQ","plain","OQ","half"),
          ("Quarter or three quarters","OY","quarter","OY","most"),
          ("Start with text or a quarter portrait","OY","zero","OY","quarter"),
          ("An eighth or a quarter","OJ","eighth","OY","quarter"),
          ("Quarter or three eighths","OY","quarter","OJ","threeeighths"),
          ("Three eighths or half","OJ","threeeighths","OQ","half"),
          ("Omit the portrait from the prompt","OC","direct","OC","latent"),
          ("Omit the VAE representation","OC","direct","OI","vision"),
          ("Adapter without portrait","OI","bare","OI","patch"),
          ("Two ways to supply a portrait","OC","latent","OI","vision"))),
    *((label+" · expression wording","scene",b,"named",b,"visible")
      for label,b in (("Krea","MK"),("Z-Image","MZ"),("Krea with Alex","MA"))),
    ("Same expression and wording on Krea or Z", "scene", "MK", "visible", "MZ", "visible"),
    ("Portrait conditioning and expression", "scene", "MK", "visible", "MA", "visible"),
    ("Short instruction, add depth", "scene", "VE", "short", "DV", "brief100"),
    ("Empty instruction, add depth", "scene", "VE", "blank", "DV", "blank100"),
    ("Depth and photograph, describe contact", "scene", "DV", "brief100", "DV", "touch100"),
    ("Photograph only, add a short request", "scene", "VE", "blank", "VE", "short"),
    ("Short request and depth, additional seeds", "scene", "VW", "short", "DW", "brief100"),
    ("Empty request and depth, additional seeds", "scene", "VW", "blank", "DW", "blank100"),
    ("Describe contact, additional seeds", "scene", "DW", "brief100", "DW", "touch100"),
    ("Five steps of depth on Turbo", "scene", "DT", "turbo_full", "DT", "turbo_five"),
    ("Depth during the two RAW steps", "scene", "DT", "raw_none", "DT", "raw_two"),
    ("Depth scene, optional texture pass", "post", "DI", "alex", "DI", "alex_z"),
    ("Keep or release the geometry for a change", "scene", "DQ", "extra", "DQ", "shorter"),
    ("Short request, smaller photo in the encoder", "scene", "DR", "source", "DR", "cap256"),
    ("Same 512 photo, describe the desired result", "scene", "DR", "cap512", "DC", "cap512"),
    ("Full description, include the photo for two steps", "scene", "DG", "full", "DG", "first_two"),
    ("Depth with and without a small colour cue", "scene", "CN", "plain", "CN", "weak"),
    ("Small colour cue or simply omit that frequency band", "scene", "CN", "zero", "CN", "weak"),
    ("Photo setting from the noise paper", "scene", "CN", "plain", "CN", "photo"),
    ("Colour cue on the photo without depth", "scene", "CO", "plain", "CO", "weak"),
    ("Keep or omit the standard instruction", "scene", "DQ", "alone", "DQ", "extra"),
    ("Euler and LCM", "scene", "RS", "euler", "RS", "lcm"),
    ("Change the injected noise", "scene", "ET", "zero", "ET", "half"),
    ("Change the solver", "scene", "ET", "half", "ET", "heun_half"),
    ("Negative blur direction", "scene", "ST", "plain", "ST", "clear"),
    ("Positive blur direction", "scene", "ST", "plain", "ST", "soft"),
    ("Positive detail direction", "scene", "ST", "plain", "ST", "texture"),
    ("Negative detail direction", "scene", "ST", "plain", "ST", "quiet"),
    ("Restrict steering to the last two steps", "scene", "ST", "clear", "ST", "late"),
    ("RES multistep, change the schedule", "scene", "RS", "multi", "RS", "multi_bong"),
    ("RES two-stage, change the schedule", "scene", "RS", "two", "RS", "two_bong"),
    ("Realistic Snapshot 0.5", "scene", "CS", "bare", "CS", "snap05"),
    ("Casual Snapshot V2", "scene", "CS", "bare", "CS", "v2"),
    ("Casual Snapshot V2, add the trigger", "scene", "CS", "v2", "CS", "v2_word"),
    ("Mobile Snapshot V2", "scene", "CS", "bare", "CS", "rh2"),
    ("Four steps, add texture pass", "final", "JA", "step4_short_off", "JA", "step4_short_z33"),
    ("Five steps, add texture pass", "final", "J5", "step5_short_off", "J5", "step5_short_z33"),
    ("Head description, add texture pass", "final", "TH", "head", "TH", "head_z"),
    ("Ask about the head", "final", "TH", "check", "TH", "head"),
    ("Smile cue", "final", "TN", "lips", "TN", "lips_smile"),
    ("Protect the folds and soften dark edges", "post", "SB", "guided", "SB", "guided_edge"),
    ("Adjust the shadow exposure", "post", "SB", "neutral", "SB", "guided"),
    ("Reference colour adjustment", "final", "CG", "neutral", "CG", "cg35"),
    ("Set an action", "scene", "AW", "objects", "AW", "action"),
    ("Describe what is touching", "scene", "AW", "action", "AX", "visible_state"),
    ("Add the camera position", "scene", "AX", "visible_state", "AX", "viewpoint"),
    ("Same action with Z-Image or Krea", "scene", "AW", "action", "ZA", "action"),
    ("Specify visible contact with Z-Image", "scene", "ZA", "action", "ZX", "visible_state"),
    ("Z-Image with or without a depth map", "scene", "ZP", "text", "ZP", "normal"),
    ("Stop the Z-Image depth cue early", "scene", "ZP", "normal", "ZP", "early"),
    ("UNPOSED with simple schedule", "scene", "UP", "simple_off", "UP", "simple_on"),
    ("UNPOSED with ancestral sampler", "scene", "UP", "ancestral_off", "UP", "ancestral_on"),
    ("UNPOSED with flow shift", "scene", "UP", "flow6_off", "UP", "flow6_on"),
    ("Early diversity adapter", "scene", "SD", "off", "SD", "early"),
    ("Add an arm leaving the frame", "scene", "SF", "selfie_plain", "SF", "selfie_arm"),
    ("Hold the phone low or describe the ceiling", "scene", "SF", "selfie_low", "SF", "selfie_ceiling"),
    ("Specify the shoulder turn", "scene", "SF", "selfie_turn", "SF", "selfie_twist"),
    ("Visible arm with Alex", "scene", "OS", "selfie_plain", "OS", "selfie_arm"),
    ("Visible phone with Alex", "scene", "OS", "selfie_low", "OS", "selfie_ceiling"),
    ("Shoulder turn with Alex", "scene", "OS", "selfie_turn", "OS", "selfie_twist"),
    *((label+" · "+shot,"scene",a,shot+"_"+v,b,shot+"_"+other)
      for shot in ("ceiling","twist") for label,a,v,b,other in (
          ("Start with the photo or add after two","OX","repeat","OX","two"),
          ("Introduce Alex at two or four","OX","two","OX","four"),
          ("Only text or wait two steps","OP","text","OX","two"),
          ("Introduce Alex at one or three","OP","one","OP","three"))),
    ("Texture adapter without a trigger", "scene", "SK", "bare", "SK", "strong"),
    ("Control for the texture trigger", "scene", "SK", "word", "SK", "strong_word"),
    ("Change texture strength", "scene", "SK", "light_word", "SK", "strong_word"),
    ("Texture with another sampler", "scene", "SKB", "word", "SKB", "strong_word"),
    ("Change schedule with texture", "scene", "SK", "strong_word", "SKB", "strong_word"),
    ("One Take with and without Alex", "scene", "OU", "disabled", "OU", "blank"),
    ("One Take with an explicit request", "scene", "OU", "blank", "OU", "edit"),
    ("Change opening detail only", "scene", "OE", "full", "OE", "early"),
    ("Change later detail only", "scene", "OE", "full", "OE", "late"),
    ("Reduce opening detail, same empty request", "scene", "OH", "full", "OH", "early"),
    ("Describe Alex in the late prompt", "scene", "OH", "full", "OH", "word"),
    ("Add the request with a smaller first input", "scene", "OH", "early", "OE", "early"),
    ("Describe the target in place of a short edit", "scene", "OW", "full", "OW", "target"),
    ("Change only the sampling before 48 visual tokens", "scene", "OF", "grid240", "OF", "early"),
    ("Change the edit area", "scene", "LM", "small", "LM", "room"),
    ("Use a region or the whole frame", "scene", "LM", "small", "LM", "all"),
    ("Use a region or the whole frame for identity", "scene", "LH", "small", "LH", "all"),
    ("Change the late request after a local change", "scene", "LM", "small", "LPK", "small"),
    ("A second composition with Alex", "scene", "XA", "scene", "XA", "both3"),
    ("A second composition at different timings", "scene", "XA", "both3", "XA", "both2"),
    ("Describe the action at the end", "scene", "XB", "both3", "XB", "late"),
    ("Increase the scale at the start", "scene", "PG", "full", "PG", "open6"),
    ("Increase the scale at the end", "scene", "PG", "full", "PG", "end6"),
    ("Where should the scale change?", "scene", "PG", "open6", "PG", "end6"),
    ("Describe the action at the start too", "scene", "XB", "late", "XB", "joint"),
    ("Repeat with a late instruction", "scene", "XD", "both3", "XD", "late"),
    ("Repeat with the instruction throughout", "scene", "XD", "late", "XD", "joint"),
    ("End the portrait instruction before the final steps", "scene", "XC", "continuous", "XC", "early"),
    ("Move the two portrait steps", "scene", "XC", "early", "XC", "last"),
    ("Hold the portrait back two steps", "scene", "LD", "same2", "LD", "text2"),
    ("Hold the portrait back four steps", "scene", "LD", "text2", "LD", "text4"),
    ("Name a single subject", "scene", "LD", "text2", "LD", "named2"),
    ("Alex adapter in isolation", "scene", "LP", "off", "LP", "full"),
    ("Full adapter or attention only", "scene", "LP", "full", "LP", "attention"),
    ("Keep or drop text fusion", "scene", "LP", "full", "LP", "no_fusion"),
    ("Early pose control with words", "scene", "RX", "words", "RX", "map"),
    ("Early pose control with the scene photo", "scene", "RX", "photo_first", "RX", "both"),
    ("Long caption or short instruction", "scene", "RX", "both", "RX", "brief"),
    ("Keep the scene in the later prompt", "scene", "RY", "plain", "RY", "both2"),
    ("Two or three opening steps", "scene", "RZ", "both2", "RZ", "both3"),
    ("Three or four opening steps", "scene", "RZ", "both3", "RZ", "both4"),
    ("Change guidance throughout", "scene", "GC", "one", "GC", "flat"),
    ("Guidance in the first or last four steps", "scene", "GC", "early", "GC", "late"),
    ("Keep the photo on the empty prompt", "scene", "GC", "early", "GC", "text"),
    ("Introduce Alex at step 2 or step 5", "scene", "RY", "both1", "RY", "both4"),
    ("Keep or drop MLP inputs", "scene", "LP", "full", "LP", "no_mlp_in"),
    ("Appearance words, same adapter", "scene", "LQ", "full", "LQ", "full_words"),
    ("Appearance words, same attention layers", "scene", "LQ", "attention", "LQ", "attention_words"),
    ("Appearance words alone", "scene", "LQ", "off", "LQ", "off_words"),
    ("Change only the portrait crop", "scene", "LN", "whole2", "LN", "text2"),
    ("Show the head crop later", "scene", "LN", "same2", "LN", "text2"),
    ("Change the ReID crop", "scene", "RI", "whole", "RI", "head"),
    ("Reduce ReID strength", "scene", "RI", "head", "RI", "weak"),
    ("Change ReID checkpoint precision", "scene", "RI", "head", "RI", "fp8"),
    ("ReID or delayed head crop", "scene", "RI", "head", "LN", "text1"),
    ("Use a face crop", "scene", "VX", "whole", "VX", "close"),
    ("Switch the two pictures", "scene", "VX", "close", "VX", "reverse"),
    ("Add depth to two images", "scene", "VX", "close", "VY", "close"),
    *((title+" · "+label, "post","WJ",a,"WJ",b) for title,label,a,b in (
        ("Four or five scene steps","written","written4","written5"),
        ("Four or five scene steps","automatic","auto4","auto5"),
        ("Written or automatic","four steps","written4","auto4"),
        ("Written or automatic","five steps","written5","auto5"))),
    *(("Does the visitor sentence help?", "scene", "WJ",f"written{n}","WK",f"crowd{n}") for n in (4,5)),
    *((label+" · pet detail","post",b,x,b,y)
      for label,b in (("RealVisXL","WDX"),("Z-Image","WDZ"))
      for x,y in (("codec","low"),("low","mid"),("mid","high"),("mid","words"),("mid","empty"))),
    *((f"Dog behind her · {v}","scene","WD",v+"_base","WD",v+"_phone")
      for v in ("still","omit","texture")),
    *((f"Dog texture · {f}","scene","WD",a+"_"+f,"WD",b+"_"+f)
      for a,b in (("still","omit"),("still","texture")) for f in ("base","phone")),
    *((f"Friend or camera · {v}","scene","WC","friend_"+v,"WC","camera_"+v)
      for v in ("brief","moment","crowd")),
    *((f"Move other visitors · {v}","scene","WC",v+"_moment","WC",v+"_crowd")
      for v in ("friend","camera")),
    *((f"Alex wording · {v}","post","WP","original","WP",v) for v in ("one","two")),
    *((label,"post",b,x,b,y) for b in ("WI","WN","WTI","WTR") for x,y,label in (
        ("front","angle","Which portrait angle works here?"),
        ("front","smile","Does a smile travel between portraits?"),
        ("repeat","close","Does tighter framing help?"),
        ("repeat","second","Does the other angle add anything?"),
        ("front","second","One portrait or two?"))),
    *((label,"post",b,x,b,y) for b in ("WL","WG") for x,y,label in (
        ("codec","mild","Do the lightest extra steps help?"),
        ("low","medium","Small change in strength"),
        ("medium","long","Five steps or nine?"),
        ("medium","old","What happens to the eyes and chin?"))),
    *((label,"post",b,"plain",b,v) for b,v,label in (
        ("WQ","image","Lighting from image one"),("WQ","shadows","Name a specific shadow"),
        ("WQE","feature","Specify one pose detail"),("WQE","both","Specify pose detail and light"),
        ("WQS","region","Compare two parts of the scene"),("WQS","together","Expression and light"))),
    *((label,"post","WQM",x,"WQM",y) for x,y,label in (
        ("zero","half","Is this a more natural smile?"),
        ("half","all","How wide should the smile be?"),
        ("half","barely","A glimpse of the front teeth"),
        ("half","parted","A hint of a smile"))),
    *((label,"post",b,x,b,y) for b in ("MR","MS","MX","MN") for x,y,label in (
        ("close","visitors","Do the visitors look natural?"),
        ("subject","margin","Does the foreground fit?"),
        ("split","subject","Is the pose convincing?"))),
    *((label,"post","MC",v+"_"+x,"MC",v+"_"+y)
      for v in ("close","visitors")
      for x,y,label in (("second","moment","Staircase timing"),
                        ("moment","quiet","Instructions about visitors"))),
    *(("Follow the rail","post","ML",v,"ML","protect") for v in ("boxes","tight","extended")),
    *(("Room around the crowd","post","MP",v,"MP","normal") for v in ("narrow","wide")),
    *((label,"post",b,"bare",b,v) for b in ("PA","PB","PC") for v,label in (
        ("mobile","Phone cue"),("light","Local light"),("marks","Used objects"),
        ("tilt","Off-centre framing"),("all","All three visible cues"))),
    *((label,"post","PD",v,b,"all") for b in ("PA","PB") for v,label in (
        ("lit_marks","Add framing"),("lit_tilt","Add objects"),("marks_tilt","Add light"))),
    *((label,"post",b,x,c,y) for b,x,c,y,label in (
        ("LS","off","LS","shared","Does the face fit the light?"),
        ("LS","old","LS","shared","Shade around the eyes and mouth"),
        ("LSA","grid","LSA","shared","Where to measure the light"),
        ("LSA","shared","LSF","shared","How dark is the face?"))),
    *((label,"post",b,x,b,"cautious") for b in ("LSC","LSD","LSE")
      for x,label in (("off","Is the face in the same light as the room?"),
                      ("shared","Where does adjusting the light help?"))),
    *((label,"post",b,"cautious",b,x) for b in ("LSG","LSH","LSJ")
      for x,label in (("rolloff","Do shadow details survive?"),
                      ("linear","Exposure around the eyes and mouth"))),
    *(("Does the face stay the same?","post",b,"word"+v,b,"empty"+v)
      for b in ("WZP","WZN") for v in ("10","15","20")),
    *((label,"post",b,x,b,y) for b in ("WZ","WZR","WZS","WZM") for x,y,label in (
        ("custom","no_noise","Does the added noise help?"),
        ("custom","half_noise","Less noise per step"),
        ("no_noise","zero_eta","Different step direction"),
        ("zero_eta","euler","Two deterministic samplers"))),
    *((label,"post",b,x,b,"direction") for b in ("FH","FR","FW")
      for x,label in (("off","Does the face fit the light?"),("even","Direction of the light"))),
    ("Brightness versus tint","post","FX","exposure","FX","colour"),
    *((label,"post",b,x,b,y) for b in ("HEA","HEC","HEF") for x,y,label in (
        ("all","keep_eyes","Check the eyes"),
        ("off","eyes","Does the gaze belong here?"),
        ("all","keep_middle","Which one resembles Alex?"),
        ("off","keep_middle","How natural is the chin?"))),
    *((label,"post",b,x,b,y) for b in ("HEB","HED","HEG") for x,y,label in (
        ("all","keep_mouth","Check the smile"),
        ("off","skin","Can you see the change on the cheeks?"))),
    *((label,"post",b,x,b,y) for b in ("HKB","HZB","HTB","HCB") for x,y,label in (
        ("reduce","increase","Which amount of skin contrast fits the scene?"),
        ("off","fine","Does a finer pattern change the impression?"),
        ("off","detail","Can you see a difference in the skin?"))),
    *((label,"post",b,x,b,y) for b in ("WLH","WLN","WLO","WTH","WTN","WTO") for x,y,label in (
        ("plain","name","Does the trigger change the face by itself?"),
        ("light","light_name","Does the trigger matter at 0.35?"),
        ("standard","standard_name","Does the trigger matter at 0.70?"),
        ("name","light_name","With and without the Alex adapter"),
        ("light_name","standard_name","Does more Alex weight help?"))),
    *((f"Portrait alone or both images after step {n}", "post",b,f"alex{n}",b,f"pair{n}")
      for b in ("WA","WB") for n in (4,5)),
    *((f"Four or five aligned steps · {v}", "post",b,v+"4",b,v+"5")
      for b in ("WA","WB") for v in ("alex","pair")),
    ("Add depth to both high detail images", "scene", "VX", "finer", "VY", "finer"),
    ("Add depth at equal detail", "scene", "VX", "equal", "VY", "equal"),
)


def digest(s):
    return hashlib.sha256(("alexlab-deck-v1|" + s).encode()).hexdigest()[:20]


def matches(rows, contrasts=CONTRASTS):
    groups = {}
    for row in rows:
        key = (row["scene"], str(row["seed"]))
        bucket = groups.setdefault(key, {})
        pair = row["batch"], row["variant"]
        if pair in bucket:
            raise ValueError(f"Duplicate observation {key} {pair}")
        bucket[pair] = row
    seen = set()
    decks = []
    for title, stage, b0, v0, b1, v1 in contrasts:
        token = "|".join((stage, b0, v0, b1, v1))
        # Alternate order within each contrast. Use a fixed shuffle so that
        # opening the page in a second browser cannot change the comparison.
        eligible = []
        for (scene, seed), bucket in groups.items():
            left, right = bucket.get((b0, v0)), bucket.get((b1, v1))
            if not all(r and stage in r["outputs"] for r in (left, right)):
                continue
            # ComfyUI encodes the graph in PNG headers. A guarded light
            # adjustment can return identical pixels with different hashes.
            if b0==b1 and (left.get("unchanged") or right.get("unchanged")):
                continue
            frames = [
                dict(id=r["id"], batch=r["batch"], variant=r["variant"],
                     file=r["outputs"][stage], sha=r["digests"][stage]) for r in (left, right)
            ]
            if frames[0]["sha"] == frames[1]["sha"]:
                continue
            identity = digest(stage + "|" + "|".join(sorted(f["id"] + f["sha"] for f in frames)))
            if identity in seen:
                raise ValueError(f"Repeated pair {identity}")
            seen.add(identity)
            # Do not suggest a single shared source if the sources differ.
            ref = left.get("original") if left.get("original") == right.get("original") else None
            eligible.append(dict(id=identity, scene=scene, seed=seed, stage=stage, question=title,
                                 reference=ref, frames=frames))
        eligible.sort(key=lambda p: digest(p["id"] + "shuffle"))
        flip = int(digest(token), 16) % 2
        for position, pair in enumerate(eligible):
            if (flip + position) % 2:
                pair["frames"].reverse()
            decks.append((position, digest(token + str(position)), pair))
    # Interleave questions, with one example of each before the next seed.
    return [p for _, _, p in sorted(decks, key=lambda x: x[:2])]


def write_review(root, rows):
    pairs = matches(rows)
    html = Path(__file__).with_name("firstlook.html").read_text()
    payload = json.dumps(pairs, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    target = root/"first-look.html"
    if target.is_symlink() or (target.exists() and 'content="alexlab-firstlook"' not in target.read_text()):
        raise FileExistsError(target)
    with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as out:
        out.write(html.replace("/*PAIRS*/null", payload))
    Path(out.name).replace(target)
    return len(pairs)
