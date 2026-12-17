"""Curate a short evidence tour from the same verified files as the gallery."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
from runner import sha

SEEDS=(27012026,13042024,31102025)
PLACES=(("beach","Beach"),("plaza","Plaza"),("stairs","Stairs"))


def photo(title,batch,scene,seed,variant,stage="scene"):
    return title,(batch,scene,str(seed),variant),stage


def ref(scene):
    return photo("Inspiration","A",scene,SEEDS[0],"control","source")


def chapter(key,section,title,body,evidence,rows,*,focus=None):
    return dict(key=key,section=section,title=title,body=body,evidence=evidence,
                rows=rows,focus=focus or "50% 50%")


def catalogue():
    yield chapter("near","References","How close is the new photo?",
        "Left is your actual reference. In the middle, Krea used it for the first four steps "
        "on the stairs and five elsewhere. At right, Klein and the old 0.33 Z pass bring Alex into "
        "that new frame. All three used written scene descriptions.",
        "These were the three examples you preferred to the depth trials. Compare the smile on the "
        "beach, the raised hand in the plaza and the light on the stairs. Several beach visitors "
        "are still too close to the source. The plaza also has a local shadow adjustment.",
        [(name,[ref(scene),photo("New frame","J2",scene,SEEDS[0],"text"+steps),
                photo("With Alex",b,scene,SEEDS[0],v,"post")])
         for scene,name,steps,b,v in (("beach","Beach","5","J5","step5_short_z33"),
                                     ("plaza","Plaza","5","SB","guided_edge"),
                                     ("stairs","Stairs","4","JA","step4_short_z33"))])
    yield chapter("compare","Then and now","How much has changed since 017?",
        "Compare the same three locations. First open the unmarked version and check the original "
        "pose, eyewear and framing. In the second row for each place, look for people and lines "
        "near the marks. All of these are saved outputs. You can zoom in or slide between them.",
        "017 used LCM at ten steps, fixed descriptions and a different identity stack. The beach "
        "description asked for a red dress. Take Two used an empty request, five guided steps "
        "out of eight, then Klein and optional Light. All scene seeds are 27012026. This compares "
        "whole workflows with different resolutions and prompts. Only the two Take Two branches "
        "have matching crops and first descriptions. Their automatic Alex notes can differ.",
        [(name+" · "+label,[
            photo("Reference","Browser",s,SEEDS[0],"normal","crop"),*alternatives])
         for s,name in PLACES for label,alternatives in (
             ("Old and new",[photo("017","A",s,SEEDS[0],"control","post"),
                 photo("Alex before Z","Browser",s,SEEDS[0],"normal","portrait"),
                 photo("Take Two · Light","Browser",s,SEEDS[0],"normal","light")]),
             ("Take Two",[photo("First scene","Browser",s,SEEDS[0],"normal","scene"),
                 photo("Light · unmarked","Browser",s,SEEDS[0],"normal","light"),
                 photo("Light · visitors marked","Browser",s,SEEDS[0],"marked","light")]))],
        focus="50% 35%")
    yield chapter("shade","Alex Shade","Which pass changed the shot?",
        "Read each row from left to right. At the plaza, both requests ask for the glasses "
        "to come off. Only one switch changes. At sunset, compare her face and shoulder "
        "under the brim. Look closely at the hands on the stairs and the people at the beach.",
        "Actual browser runs at seed 27012026. On the first two rows, Shade skips the "
        "lighting change because the head moved. At sunset the shoulder was 14.3 lightness "
        "points brighter than the face, then 2.1 after the face edit, 1.9 after Light and "
        "10.3 after Shade. The last two examples use no photo. The last also has no request.",
        [(title,[photo(t,"Shade",scene,SEEDS[0],name,k) for k,t in (
            ("scene","Scene"),("portrait","With Alex"),("light","Light"),("shade","Shade"))])
         for scene,name,title in (
             ("plaza","follow","Release the photo and edit LoRA"),
             ("plaza","edit","Release the photo and keep the edit LoRA"),
             ("sunset","sunset","Sunset · automatic light correction"),
             ("stairs","marked","Stairs · earlier change inside the marks"),
             ("beach","beach","Beach · no written request"),
             ("prompt","empty","Bookshop · text only, Shade off"),
             ("fallback","take","Default example · no photo or request"))],
        focus="50% 34%")
    yield chapter("visitors","Background people","Can we change the crowd without losing the pose?",
        "Check the white shirt and the bar on the beach, then the visitor upstairs. "
        "Five steps keeps the photo longer. The next version lets go two steps sooner in a few "
        "boxes around the visitors. The last one lets go everywhere except around the subject.",
        "The smaller intervention also removes a screenshot arrow. It can bend a rail. "
        "Changing more of the frame puts another woman directly above the subject on the stairs. "
        "One seed per location. These are first renders, before the Alex edit.",
        [(name,[ref(scene),photo("Five steps","MR",scene,SEEDS[0],"close"),
                photo("Change visitors","MR",scene,SEEDS[0],"visitors"),
                photo("Change surroundings","MR",scene,SEEDS[0],"margin")])
         for scene,name in PLACES],focus="50% 30%")
    yield chapter("repeatvisit","Another seed","Does this work the second time?",
        "Look for the group at the bar, the visitors on the right of the bridge and the woman "
        "in red upstairs. The middle two pictures differ only in which areas follow the "
        "scene photo for five steps. The last lets go of almost all the background after three.",
        "The face centre moves at most two pixels per axis between the two middle pictures. "
        "The first and second tests used different seeds and timing words. On the stairs the "
        "source already has two offset rail sections. Also watch the newly occupied landing.",
        [(name,[ref(scene),photo("Five steps","MX",scene,SEEDS[1],"close"),
                photo("Change visitors","MX",scene,SEEDS[1],"visitors"),
                photo("Change surroundings","MX",scene,SEEDS[1],"margin")])
         for scene,name in PLACES],focus="50% 30%")
    yield chapter("landing","Extra people","Why did three people appear on the landing?",
        "Look to the right of her head. Compare the middle and right pictures. I removed only "
        "“Other visitors stand in new positions.” The first two keep that sentence and change "
        "the opening timing phrase. Each seed has a second row with earlier changes upstairs.",
        "At seed 13042024 the new group disappears in both rows. Neither other seed adds that "
        "group. The visitor upstairs is a separate issue. The last row changes her appearance "
        "twice and then leaves the window empty. Controls repeat the counts with small pixel differences.",
        [(f"{s}  /  {label}",[
             photo("A second photo","MC","stairs",s,k+"_second"),
             photo("A moment later","MC","stairs",s,k+"_moment"),
             photo("Drop visitor sentence","MC","stairs",s,k+"_quiet")])
         for s in (SEEDS[1],SEEDS[0],SEEDS[2]) for k,label in
         (("close","Five steps"),("visitors","Upstairs changes sooner"))],focus="68% 23%")
    yield chapter("landing2","Visitors and camera","Did the phone style add those people?",
        "Look at the landing to the right of her head. Compare two consecutive rows "
        "for each seed. The second drops the sentence “Other visitors stand in new "
        "positions.” The original person upstairs at the bright window is a separate issue.",
        "With that sentence the landing filled in five of nine takes, including all three "
        "with the phone adapter on for the entire shot. Without the sentence it stayed "
        "empty in all nine. All used one staircase, five steps of photo guidance and "
        "three steps of text only. Both phone variants use Lenovo at 1.6.",
        [(f"{n} · {title}",[photo(t,"KCC","stairs",n,v+"_"+q) for t,v in (
            ("No camera LoRA","base"),("Phone throughout","phone16"),("Phone at end","tail"))])
         for n in SEEDS for q,title in (("with","Ask to move visitors"),("without","No visitor sentence"))],
        focus="81% 38%")
    yield chapter("friend","One person","Why did a second woman appear?",
        "Read each pair of rows in order. All 18 describe an empty beach. One version says "
        "“with her back to her friend”. The other says “with her back to the camera”. "
        "Only those two words change within each pair. The fixed photo has one woman.",
        "On the first seed, two frames in the top row repeat her hat and striped shirt on "
        "another woman. Both versions look like one person to the pose detector. No other "
        "seed added the woman. This wording was in my manual description. The automatic "
        "Alex Shade caption for this photo already refers to the camera.",
        [(f"{n} · {title}",[photo(t,"KCD","sunset",n,v+"_"+q) for t,v in (
            ("No camera LoRA","base"),("Phone throughout","phone16"),("Phone at end","tail"))])
         for n in SEEDS for q,title in (("with","Her friend"),("without","The camera"))],
        focus="35% 48%")
    yield chapter("remove","Removing glasses","How does one instruction change her arms?",
        "Look for three arms in the middle experiment on the first row. The arm near her "
        "face and the one on the rail start on the same side. The first and last renders "
        "keep the raised hand on the original side. Only the first gets both requests right.",
        "I added “Remove only her sunglasses.” to an instruction already describing visible eyes. "
        "Without it, sunglasses stayed in all nine. With it, they came off in all three full runs "
        "and all three interrupted runs, but stayed when the photo and edit model stopped at five. "
        "One scene and three seeds. These are first renders, before Alex.",
        [(f"{n} · {title}",[ref("plaza")]+[
            photo(t,"MIF","plaza",n,label+"_"+v)
            for t,v in (("All eight","all"),("Skip step 3","pause"),("First five","stop"))])
            for n in (SEEDS[2],SEEDS[0],SEEDS[1])
            for label,title in (("remove","Remove sunglasses"),("visible","Describe eyes"))],
        focus="40% 32%")
    yield chapter("tail","Last three steps","Can we keep the edit and let the scene change?",
        "Compare the sunglasses, raised hand and the people across the bridge. On the first "
        "row, the last two removed the glasses. The middle one gave the buildings and "
        "bystanders more room to change. Check the shoes and the chain of the bag too.",
        "Same instruction and first five steps. In the last three, keeping the General Edit "
        "LoRA removed the sunglasses in all twelve trials that used it. They stayed on in "
        "all six without it. Vision means an instruction that also sees the photo. Layout "
        "feeds an aligned version of the photo to the sampler. One plaza, three seeds, before Alex.",
        [(f"{n} · {title}",[ref("plaza")]+[
            photo(t,"MFX","plaza",n,v) for t,v in items])
            for n in (SEEDS[0],SEEDS[1],SEEDS[2])
            for title,items in (
                ("With text after five",(("Text only","stop"),("Edit LoRA","adapter"),
                                         ("Edit with both","all"))),
                ("With one photo path",(("Vision only","vision"),("Edit + vision","grounded"),
                                        ("Edit + layout","latent"))))],
        focus="40% 32%")
    yield chapter("changes","One change","What if I only want a different colour?",
        "One Krea seed, before the Alex edit. The short and long requests both changed "
        "the dresses. Only the short request directly said to remove the sunglasses. "
        "Watch the raised hand on the plaza, the shoulder straps at the beach, and the rail.",
        "On step three, the short request switches to the longer description as it lets go "
        "of the photo. The hand disappears in this version. All the other breaks keep the "
        "words fixed. A longer break changes the location and clothing. The last three "
        "steps alone change people's faces. Neither dress test establishes the cause of the "
        "earlier workflow's failure.",
        [(name+" · "+label,[ref(s)]+[photo(t,"MI",s,SEEDS[0],v) for t,v in values])
         for s,name in PLACES for label,values in (
             ("Requests",[("Short","instruction"),("Long","caption"),("Pause and switch","switch")]),
             ("One description",[("Skip step 3","return"),("Skip 3 to 5","long"),
                                 ("Finish without photo","stop")]))],focus="40% 28%")
    yield chapter("survival","Alex in a crowd","What stays after adding Alex?",
        "Compare the people on either side of Alex. These are finished posts with the same "
        "identity instructions, seed and Light setting. Only the first render changes. "
        "In the last column, a few areas follow the reference for three steps instead of five.",
        "Check the pose and the bystanders separately. At the bar the group in white and red "
        "has moved. Upstairs the visitor in red disappears. Watch the bend in the handrail "
        "and the straight roof edge on the beach. The boxes were drawn by hand.",
        [(name,[ref(scene),photo("Five steps","MHR",scene,SEEDS[0],"close_short","post"),
                photo("Change visitors","MHR",scene,SEEDS[0],"visitors_short","post")])
         for scene,name in PLACES],focus="50% 32%")
    yield chapter("neighbour","Hair mask","Whose hair did the edit change?",
        "In the first row the mask reaches into the hair of the woman in black. White marks "
        "where the Alex edit can change the photo. The second row tests a check on the same files.",
        "Switch between the two masks. One connection to the left disappears. In the region "
        "marked for visitors the checked version preserves every pixel of the first render. "
        "Both versions use the same Alex edit and the same final edge width.",
        [(tag,[photo(label,"HB","beach",SEEDS[0],v,stage) for label,v,stage in row])
         for tag,row in (
            ("Original",[("First render","close_short_original","scene"),
                         ("Original mask","close_short_original","mask"),
                         ("After Light","close_short_original","final")]),
            ("Checked",[("First render","close_short_guard","scene"),
                        ("Checked mask","close_short_guard","mask"),
                        ("After Light","close_short_guard","final")]),
            ("Compare masks",[("Original mask","close_short_original","mask"),
                              ("Checked mask","close_short_guard","mask")]),
            ("Compare results",[("Original","close_short_original","final"),
                                ("Checked","close_short_guard","final")]))],focus="42% 34%")
    yield chapter("sunglasses","Missing glasses","Could two words change Alex?",
        "Each row uses the same first render and identity seed. The middle photo uses a "
        "clothing description. At right, the only addition is “and sunglasses”. Choose any of "
        "the eight comparisons. Bag and Watch identify the descriptions that the camera reader wrote.",
        "All eight named edits kept sunglasses. Two of eight also kept them without the cue. "
        "At the second seed, the watch caption worked without help in both frames. Shape and "
        "colour still change. Both first renders come from one plaza photo.",
        [(f"{i} · {name} · {word}",[
             photo("First render","MGL","plaza",seed,base+"_off","scene"),
             photo("No mention","MGL","plaza",seed,base+"_off","post"),
             photo("And sunglasses","MGL","plaza",seed,base+"_on","post")])
         for i,seed in enumerate(SEEDS[:2],1)
         for v,name in (("close","Five steps"),("visitors","New visitors"))
         for word in ("Bag","Watch") for base in [v+"_"+word.lower()]],focus="32% 16%")
    yield chapter("lenses","False glasses","What made the bookshop different?",
        "Check the eyes in the first shot on each row. Neither woman at the bookshop has "
        "glasses. The original question predicted clear frames twice there. Look at the "
        "faces at the food cart and the two bus shots where the top of the glasses is cut off.",
        "Asking for evidence at the nose and temple got all 18 right. Keeping the old "
        "question and cropping to the head also worked. One bookshop picture was already "
        "known. All 18 are first renders, before editing the face. The seed stays fixed "
        "within each row but the woman and the composition can change.",
        [(f"{place} · {seed}",[
             photo(label,"EY",s,seed,v) for label,v in
             (("No request","open"),("Clear","clear"),("Dark","dark"))])
         for s,place in (("shop","Bookshop"),("cart","Food cart"),("seat","Bus"))
         for seed in SEEDS[:2]],focus="50% 20%")
    faces=(("bakery","Bakery"),("bookshop","Bookshop"),("crossing","Crossing"))
    yield chapter("contact","Eye contact","Can she glance at the camera without turning?",
        "Open the bookshop crop first. The plain request turns her whole head. Two weights "
        "use a direction guide. Check the same face at posting size and compare the side targets. "
        "The last column of each target test shows what happens with the guide alone.",
        "On two profiles the eye edit changes where she seems to look. It does little at the "
        "crossing. The plain request moved every head too far to paste the eyes back. The red "
        "dots came from sending the guide without the matching adapter. These three photos "
        "use one edit seed. A centre target cannot guarantee eye contact.",
        [(name+" · crop",[
             photo("Before","GZ",s,162,"full","source"),
             photo("Plain request","GZ",s,162,"direct"),
             photo("Eyes · 0.5","GZ",s,162,"soft"),
             photo("Eyes · 1","GZ",s,162,"full")]) for s,name in faces]+
        [(name+" · post",[
             photo("Before","GB",s,162,"full","source"),
             photo("Eyes · 0.5","GB",s,162,"soft","post"),
             photo("Eyes · 1","GB",s,162,"full","post"),
             photo("Selected area","GB",s,162,"full","mask")]) for s,name in faces]+
        [(name+" · targets",[
             photo("Left","GZ",s,162,"left"),photo("Centre","GZ",s,162,"full"),
             photo("Right","GZ",s,162,"right"),photo("Guide alone","GZ",s,162,"target")])
         for s,name in faces],focus="50% 45%")
    yield chapter("fresh","New places","What changed on three other photographs?",
        "Each row starts with a different reference and the same seed. The new frame used the "
        "photograph for four of eight steps, then its description alone. The sunset request was blank. "
        "The other two had written instructions.",
        "At sunset the smile fades after adding Alex. At home the dog already looks like a toy "
        "in the middle picture. The last row shows how much red reaches the cheek and hair. Switch to detail "
        "view before deciding whether the face belongs in each picture.",
        [(name,[photo(title,"WJ",scene,SEEDS[0],v,stage)
                for title,stage in (("Inspiration","source"),("New frame","scene"),("With Alex","post"))])
         for scene,name,v in (("sunset","Beach at sunset","auto4"),("sofa","At home","written4"),
                              ("leaves","Flash and red leaves","written4"))])
    changes=(("sunset","Beach at sunset","one"),("leaves","Flash and red leaves","one"),
             ("sofa","At home","two"))
    yield chapter("drift","Identity","When does the face change?",
        "Left is the new Krea frame. In the middle, Klein introduced Alex. At right, Z-Image "
        "reworked the same edit at 0.33. Both finishes protect the rest of the picture. "
        "Try detail view and look at the eyelids, bridge of the nose, lips and freckles.",
        "All 27 distinct edits on 12 generated frames scored lower against six other Alex "
        "portraits after Z. The loss is already present before compositing. These three scenes "
        "share first frames across seeds. The middle column also has identity misses.",
        [(name+" · "+str(seed),[photo(label,"WP",s,seed,v,stage) for stage,label in
            (("scene","Before Alex"),("off","Alex without Z"),("post","With Z"))])
         for s,name,v in changes for seed in SEEDS[:2]])
    yield chapter("angletest","Alex from two angles","Can a second portrait keep the smile?",
        "Compare the middle pictures on each first row. Both supply two photos to Klein. "
        "Only the second one changes, from another copy of the front to a three-quarter view. "
        "The next row shows the first scene and three single-portrait alternatives.",
        "On three scenes and two identity seeds, the second angle beat the duplicate on "
        "the median similarity to six withheld views. On both sunsets the smile faded. "
        "A single smiling reference brought the teeth back. Each post stops before Z.",
        [(f"{label} · {seed} · {kind}",items)
         for s,label in (("sunset","Sunset"),("leaves","Flash"),("sofa","Sofa"))
         for b,seed in (("WI",SEEDS[0]),("WN",SEEDS[1]))
         for kind,items in (
            ("Second input",[photo(title,b,s,seed,v,"post") for title,v in (
                ("Front","front"),("Front twice","repeat"),("Front + side","second"),("Front + crop","close"))]),
            ("One input",[photo("First scene",b,s,seed,"front","scene")]+[
                 photo(title,b,s,seed,v,"post") for title,v in (
                     ("Front","front"),("Smile","smile"),("Side","angle"))]))],
        focus="52% 38%")
    yield chapter("finish","Light finish","How much of Alex survives the redraw?",
        "Same photo and same Klein edit across each row. Left keeps that edit. The other two "
        "run Z-Image Turbo for five steps at different strengths. Inspect her eyes, the corners "
        "of her mouth and the shadow from the hat.",
        "You preferred 0.15 as a compromise. It still moved the likeness check away from Alex "
        "in all three. View the photo at normal size as well as the enlarged face. The red leaves "
        "and sunset use the short edit hints. The indoor photo uses an eyelid and hair description.",
        [(name,[photo(title,"WL",s,SEEDS[0],v,st) for title,v,st in (
            ("Portrait before Z","mild","off"),("Light · 0.15","mild","post"),
            ("Earlier · 0.33","old","post"))]) for s,name,_ in changes])
    yield chapter("blank","Empty prompt","Does deleting the last word help?",
        "Each row uses the same Alex edit and noise. The first photo skips Z. Next, Z sees "
        "the word “realism” at 0.15. Then it sees no words at 0.15 or 0.10. Compare the eyelids, "
        "catchlights and cheeks before looking at individual pores.",
        "Removing the word helped the fixed likeness score in four of nine pairs across three "
        "strengths. Lowering the strength from 0.15 to 0.10 helped in five of six pairs. "
        "The sunset example barely moved. The score cannot say whether the skin looks natural.",
        [(name,[photo(title,"WZP",s,SEEDS[0],v,t) for v,t,title in (
            ("word15","off","Without Z"),("word15","post","Realism · 0.15"),
            ("empty15","post","Empty · 0.15"),("empty10","post","Empty · 0.10"))])
         for s,name,_ in changes],focus="50% 33%")
    yield chapter("skin","Fine detail","What can we change without redrawing the face?",
        "Each row uses the same Alex edit and a fixed outline. The two middle pictures "
        "take just fine skin detail, then fine and medium detail from the Light render. "
        "The last image uses Light on the entire edited head.",
        "At normal size the middle pictures are difficult to tell apart. Look at the texture "
        "of her cheek. The full Light version changes the mouth and eyelids too. The small "
        "skin adjustment alone misses that part of the change.",
        [(name,[photo(title,b,s,SEEDS[0],v,"post") for title,b,v in (
            ("Before Z","HKB","off"),("Fine only","HKB","fine"),
            ("Fine and medium","HKB","detail"),("Full Light","WL","mild"))])
         for s,name,_ in changes])
    yield chapter("adapter","Alex LoRA","Does the old face adapter have a second use?",
        "Only the face edit gets the Alex LoRA. The first render and the 0.15 finish stay fixed. "
        "The second column contains the trigger in the prompt with the LoRA turned off. "
        "It matters because that word alone changes the result.",
        "At this seed, 0.35 with the word moved the likeness check closer to Alex in all three "
        "pictures compared with the word by itself. Compare her smile at sunset and her head "
        "angle on the sofa. A closer score can cost an expression.",
        [(name,[photo(title,"WTH",s,SEEDS[0],v,"post") for title,v in (
            ("Light alone","plain"),("Word only","name"),("Word + 0.35","light_name"),
            ("Word + 0.70","standard_name"))]) for s,name,_ in changes])
    yield chapter("repeat","LoRA retest","Does 0.35 also help on the earlier scenes?",
        "Each row uses the same scene and the same Alex portrait as the earlier comparison. "
        "The second column changes only the prompt. The third adds the LoRA with its trigger. "
        "The last omits the trigger but keeps that same LoRA. All four get Light.",
        "The third column scored lower than the first on the stairs and plaza. The beach went "
        "either way depending on how the check aligned the eyes. Compare the mouth on the stairs. "
        "The trigger alone can move the lips. The earlier improvement did not hold across places.",
        [(name,[photo(title,"WTO",s,SEEDS[0],v,"post") for title,v in (
            ("Light alone","plain"),("Word only","name"),("Word + 0.35","light_name"),
            ("0.35 alone","light"))]) for s,name in PLACES])
    yield chapter("room","At home","Why does the dog look plastic?",
        "These are first renders, before Alex. Each row uses the same scene and seed. "
        "Second column asks for a slightly softer room behind her. Third adds details about "
        "the fur and fabric. Last keeps the softer room but omits the dog from the text.",
        "In detail view, compare the muzzle and catchlights. Softer focus changes the cushion "
        "and the room as well as the dog. Asking for worn fabric leaves bright marks. Omitting "
        "the dog turned it into a pale blanket in all six trials, including three without the "
        "softness instruction. Each row here shows four of the six settings.",
        [("Seed "+str(seed),[photo(title,"WD","sofa",seed,v) for title,v in (
            ("Short description","still_base"),("Softer room","still_phone"),
            ("More detail","texture_phone"),("Dog omitted","omit_phone"))])
         for seed in SEEDS],focus="98% 67%")
    yield chapter("hint","Edit words","Which details survive a short instruction?",
        "Same Klein seed within each row. Same initial photograph and no Z pass. At sunset "
        "compare naming the smile with describing the lip corners. In the flash scene first "
        "remove red light on the hair, then remove the flash instruction too.",
        "A hint of the smile comes back on both seeds. Removing red light changes hair in "
        "both pictures and substantially reduces cheek redness in one. On the sofa "
        "a concrete shadow over the eyelids has more effect than a general light instruction. "
        "None of those fixes by itself makes the face feel like Alex.",
        [(name+" · "+str(seed),[photo(label,"WP",s,seed,v,"off") for v,label in
            zip(("original","one","two"),labels,strict=True)])
         for (s,name,_),labels in zip(changes,(("Original","Keep her gentle smile","Lip corners lift"),
            ("Red on the hair","Remove red","Also remove flash"),("Original","Soft light","Shadow on lids")),
            strict=True) for seed in SEEDS[:2]])
    yield chapter("gesture","Subtlety","Does the edit go too far?",
        "The first picture is the generated scene before the face edit. All three edits "
        "use the same neutral portrait. At sunset we asked for a narrow line of teeth. "
        "Under the cap we named the direction of the nose. On the sofa we asked for closed eyes.",
        "Both smiles open too far. With the new phrase the gap between the lips grows to "
        "22% of mouth width, compared with about 13% in the first render. The cap shot "
        "turns further than the first render with or without the direction. On the sofa "
        "the eyes were already shut. Adding relative lighting details leaves the hat shade weak.",
        [(f"{name} · {seed}",[photo(label,b,s,seed,v,stage) for label,b,v,stage in (
            ("First render","WQE","plain","scene"),("Alex Light","WQE","plain","post"),
            ("One feature","WQE","feature","post"),("Feature and light","WQS","together","post"))])
         for s,name,_ in changes for seed in SEEDS[:2]])
    smile_rows=(("First render","Gentle","25%","50%"),("First render","50%","75%","100%"),
                ("Parted lips","Barely apart","Sliver of white","Relaxed cheeks"))
    choices=(("scene","zero","quarter","half"),("scene","half","high","all"),
             ("parted","barely","sliver","relaxed"))
    yield chapter("features","Eyes & mouth","Which changes make her look different?",
        "Each row uses the same two posts. The last two columns keep parts of the earlier "
        "Alex edit underneath the finish. Zoom to check the eyelids, lip line and upper cheeks. "
        "The centre includes both eyes, the nose and the mouth.",
        "On red leaves a small area around the eyes explains much of the drop in the "
        "likeness check. Keeping the eyes helped less on the sofa, and hurt the score on "
        "the beach with glasses and on the stairs. These are exploratory composites.",
        [(f"{setting} · {name}",[photo(title,b,s,SEEDS[0],v,"post") for title,v in (
            ("Before Z","off"),("With Z","all"),("Keep eyes","keep_eyes"),
            ("Keep centre","keep_middle"))])
         for b,setting,locs in (("HEA","Light",changes),("HEF","Light",PLACES),("HEC","0.33",changes))
         for s,name,*_ in locs],focus="49% 35%")
    yield chapter("smile","Smile","Can we dial in a smaller smile?",
        "Each seed starts from one photo. In the first two comparisons, we mix two predictions "
        "at each Alex step. The percentage is the weight on the instruction about teeth. "
        "In the last comparison we try four different phrasings on their own.",
        "Twice the lips go from nearly shut at 25% to wider apart than in the first render at "
        "50%. The eyes and chin move too. At seed 27012026 the phrase “a sliver of white” "
        "makes the teeth look like a white bar. Try detail view to check the eyes and mouth.",
        [(f"{name} · {seed}",[photo(title,"WQM","sunset",seed,"zero" if v=="scene" else v,
            "scene" if v=="scene" else "post") for title,v in zip(titles,variants,strict=True)])
         for name,titles,variants in zip(("0–50%","50–100%","Wording"),smile_rows,choices,strict=True)
         for seed in SEEDS[:2]],focus="55% 40%")
    yield chapter("light","Skin light","Can we borrow the scene’s light?",
        "The left image is the regenerated scene that supplies the light. The middle and right "
        "show the finished edit before and after a local adjustment. Correction uses only the "
        "light and tint of skin patches that can be matched across these two faces.",
        "The change in light from forehead to chin moved closer to the guide in 13 of 15 "
        "adjusted pairs. Three other pairs skipped the correction because the head moved. "
        "Check the edges of the eyelids and lips. Full strength can leave a dark outline.",
        [(name,[photo("Light guide","FW",s,SEEDS[0],"direction","source"),
                photo("Before","FW",s,SEEDS[0],"off","post"),
                photo("With adjustment","FW",s,SEEDS[0],"direction","post")])
         for s,name,_ in changes])
    yield chapter("brim","Hat and shadows","Where did the shade go?",
        "Each pair of rows uses the same scene with two seeds for the Alex edit. "
        "The first picture supplies the light. The next is Alex Light. The last two change only the "
        "brightness across her face, measured on skin visible in both versions.",
        "On both sunset edits full correction restores the average shade under the hat. Watch the "
        "mouth and eyes. Inside, it makes one face too dark. The final column shows why this "
        "setting stays experimental. Zoom in on the eyelashes and the hair.",
        [(f"{name} · {seed}",[photo(label,b,s,seed,v,stage) for label,b,v,stage in (
            ("First render","LS","off","source"),("Alex Light","LS","off","post"),
            ("60%","LS","shared","post"),("Full","LSF","shared","post"))])
         for s,name,_ in changes for seed in SEEDS[:2]])
    yield chapter("exposure","Portrait light","Would a darker Alex input keep the shadow?",
        "Look at the gap between the brightness of her cheek and her shoulder. Only the "
        "portrait supplied to Klein changed. The three posts use the same scene, request, "
        "identity seed and Light settings. Each scene repeats at another identity seed.",
        "On both sunsets, reducing the portrait to one quarter of its original light recovered "
        "only about one of the twelve lost lightness points. In the room with the green "
        "sweater the seed made a bigger difference. These trials use the same three first "
        "renders throughout. No Shade adjustment was applied.",
        [(f"{label} · {n}",[photo("First scene","XP",s,n,"native","scene")]+[
            photo(title,"XP",s,n,v,"post") for title,v in (
            ("Normal input","native"),("Half light","half"),("Quarter light","quarter"))])
         for s,label in (("sunset","Sunset"),("leaves","Flash"),("sofa","Sofa")) for n in SEEDS[:2]],
        focus="52% 38%")
    yield chapter("take","One Take","Can one render keep the original gesture?",
        "Three of eight steps use the photograph and its depth map. The remaining five bring in Alex. "
        "The request was blank. Look for differences in the people, background and camera position.",
        "The new composition keeps the tiled rail and glasses. In the plaza it misses the raised hand "
        "in every two-, three- and four-step test on both seeds. The beach also gains a flag. "
        "You rejected the plaza results. We set this path aside for reference photos.",
        [(name,[ref(scene),*[photo(f"Take {i+1}","RZ",scene,seed,"both3")
                             for i,seed in enumerate(SEEDS[1:])]]) for scene,name in PLACES])
    yield chapter("camera","Viewpoint","The camera moves when Alex enters",
        "With Alex off, both text encoders produced three views up at the face and three looks over a shoulder. "
        "Turning on Alex with the same request brought the viewpoint closer to eye level. "
        "Compare the underside of the chin and how much of her back is visible.",
        "Compare the middle and right images. They use the same BF16 encoder, seed and scene request. "
        "The Alex switch adds the adapter, portrait and identity instruction together. The original "
        "FP8 recipe is a separate baseline. All six examples come from one setting.",
        camera_rows())
    yield chapter("cameras","Camera style","Did the phone adapter move her arm?",
        "Compare the first three frames with the last one in each phone row. At the red leaves, "
        "look at the arm that reaches out of the picture. On the stairs, watch the landing. "
        "The second row for each place combines the two adapters.",
        "Same input, prompt and seed within each scene. All photographs here come before "
        "the Alex edit. Phone uses Lenovo. Canon uses 1.0. The late phone option uses 1.6 "
        "for the last three steps on the first three scenes or four on the rest. Both full "
        "phone settings raised the arm by 162 pixels at the red leaves. The late option "
        "kept it at the original height. Each image is 1,280 pixels tall.",
        [(f"{scene} · {title}",[photo("No camera LoRA",b,s,SEEDS[0],"base")]+[
            photo(t,b,s,SEEDS[0],v) for t,v in items])
         for b,scenes in (("KCA",PLACES),("KCB",(("sunset","Sunset"),("leaves","Leaves"),("sofa","Sofa"))))
         for s,scene in scenes for title,items in (
            ("Phone",(("Phone 1.2","phone12"),("Phone 1.6","phone16"),("Phone at end","tail"))),
            ("Both",(("Phone 1.6","phone16"),("Canon","canon"),("Both","pair"))))],
        focus="40% 32%")
    yield chapter("moment","Step one","An over-the-shoulder shot becomes a selfie",
        "Two predictions use the same starting noise. The percentages show how much of the first "
        "step came from the Alex version. After that, all three use her portrait for seven steps. "
        "Follow the sweater from left to right.",
        "At 25% all three subjects keep their backs turned. At 50% the chest faces the lens. "
        "In the first row the extra phone disappears at 25%. The view from below is less consistent. "
        "All six comparisons use one bakery, three seeds and no scene photo. The percentages control "
        "the first step only. They do not measure likeness.",
        [(name+" · "+str(i+1),[photo(label,b,"bakery",seed,shot+"_"+v)
          for label,b,v in (("0%","OY","zero"),("25%","OY","quarter"),("50%","OQ","half"))])
         for shot,name in (("twist","Shoulder"),("ceiling","Low view"))
         for i,seed in enumerate(SEEDS)],focus="45% 45%")
    yield chapter("street","Outside","When does the camera move?",
        "Each row uses one new seed. Start with the tram stop, then try the street crossing. "
        "The first step uses different amounts of the portrait. For the other seven steps the "
        "portrait is fully active. There is no scene photograph in this test.",
        "At 25% all six kept the look over the shoulder. At 50% the tram images turned around. "
        "The crossing was different. Two still show her back, while one switches the side of the "
        "head turn. Look at the sweater and signs as well as the face.",
        [(name+" · "+str(i+1),[photo(label,"TV",scene,seed,v)
          for label,v in (("0%","zero"),("25%","quarter"),("50%","half"))])
         for scene,name in (("platformside","Tram"),("crossing","Street"))
         for i,seed in enumerate((706134,706201,706239))],focus="48% 58%")
    yield chapter("ordinary","Phone photos","Does saying “phone” make a snapshot?",
        "Everything here starts with the same Alex portrait. The location, words and seed "
        "stay fixed within each row except for the single listed change. Compare the room, "
        "her pose and the face separately. A phone label moves the door, table or chair too.",
        "The framing sentence put her head right of centre in all six trials. The request "
        "for a slight tilt gave a median 8.65° lean in the five measurable frames. Two "
        "leaned the opposite way. The smaller details survived more consistently than "
        "the exact request for where the object should be.",
        [(f"{place} · {seed} · {part}",[
             photo(title,b,s,seed,v,"post") for title,v in examples])
         for s,place in (("booth","Café"),("laundry","Laundry"),("hallway","Hallway"))
         for b,seed in (("PA",706201),("PB",706134))
         for part,examples in [
             ("Scene",[("Base","bare"),("Phone","mobile"),("Light","light")]),
             ("Details",[("Objects","marks"),("Framing","tilt"),("All three","all")])
         ]])
    yield chapter("indoors","Low angles","Does the first step affect a view from below?",
        "A record shop and a parking garage replace the bakery. All three images in a row use "
        "the same seed, words and portrait. Only Alex’s contribution to the first step changes.",
        "At the record shop, all three 50% shots move closer to eye level. The garage gives a much "
        "smaller change. Look under the chin and at the ceiling. Turning the head also changes "
        "the apparent angle, so these pictures do not tell us how far the phone moved.",
        [(name+" · "+str(i+1),[photo(label,"TW",scene,seed,v)
          for label,v in (("0%","zero"),("25%","quarter"),("50%","half"))])
         for scene,name in (("recordstore","Records"),("parking","Garage"))
         for i,seed in enumerate((706134,706201,706239))],focus="50% 40%")
    yield chapter("focus","Focus","How sharp should the street be?",
        "Start with the bright road sign beyond the window. Zoom in and look at the eyelashes "
        "and the bakery rack. The filter estimates distance from the face and changes the same "
        "saved photo. Each row has an untouched original.",
        "The lighter setting left the pixels in our eye checks unchanged in 12 of 12 pictures. "
        "The stronger setting changed two of the checks by up to four levels. Both can take "
        "texture out of the distance and soften stray hairs. The next comparison tests a repair. "
        "These settings are experimental lens sizes in millimetres.",
        [(name,[photo(label,b,scene,s,v,"post") for label,v in
                zip(("Off",*values),("off","light","more"))])
         for b,values,shots in (
            ("BKN",("1.25","2.4"),CLOSE),
            ("BKW",("2.4","4.0"),WIDE))
         for name,scene,s in shots],focus="79% 44%")
    yield chapter("hair","Fine hairs","The window softens. What happens to her hair?",
        "Look for wisps against the dark window frame. Each version here uses the stronger "
        "2.4 setting. The centre column protects hair using an estimate of partial transparency. "
        "The right also brings back some of the original fine texture.",
        "In a small patch of hair on the first photo, the average change from the original "
        "dropped from 9.42 to 3.26 levels. A patch of street stayed at 6.36. We selected both "
        "patches after looking. Check the other rows for doubled strands, bright rims or grain.",
        [(name,[photo(label,"BKF",scene,s,v,"post") for label,v in
                (("Distance only","same"),("Protect hair","hair"),("Hair and texture","texture"))])
         for name,scene,s in CLOSE],focus="74% 44%")
    yield chapter("depth","Geometry","Depth helps hold the pose",
        "Both versions start with a written description and the same photo. Only the right one "
        "also gets a depth map for its first two steps. Look at the position of the torso and shoes.",
        "Median body landmark displacement, in percent of picture width, fell from 10.1 to 2.5 at the "
        "beach, 8.5 to 1.9 in the plaza and 10.9 to 4.2 on the stairs. Another tracker agreed on the "
        "direction in all three images. One seed per scene. A low median can hide a misplaced wrist.",
        [(name,[ref(scene),photo("Photo","RX",scene,SEEDS[0],"photo_first"),
                photo("Photo + depth","RX",scene,SEEDS[0],"both")]) for scene,name in PLACES])
    yield chapter("edits","Edits","The dress can change while the room stays close",
        "The full edit gives Krea a smaller view of the photo during the opening. The targeted version "
        "applies that change only within boxes chosen for this frame. Look beyond the main subject.",
        "In the targeted edit, average colour change outside the edit area fell about 81% at the beach "
        "and 90% on the stairs relative to editing the whole frame. The dress changed shape and a bag "
        "appeared. The glasses stayed in the plaza. One exploratory seed, with hand-set boxes.",
        [(name,[photo("No request","OH",scene,SEEDS[1],"full"),
                photo("Whole frame","LM",scene,SEEDS[1],"all"),
                photo("Target area","LM",scene,SEEDS[1],"small")])
            for scene,name in (("beach","Red dress"),("stairs","Blue dress"),("plaza","Remove glasses"))])
    yield chapter("expression","Expression","A laugh can turn into a small smile",
        "Each row starts with a synthetic picture. Compare blank text with a sentence describing the "
        "action, either during the last five steps or throughout. Look at eyes, jaw and shoulders.",
        "The later cue narrowed her eyes in all three kitchen shots. Her mouth opened more in two. "
        "The shoulder turn only came close to the source when guided from the start. In all three rows "
        "that also lowered the likeness score, which is sensitive to head angle. Neither instruction "
        "recovered the camera view from below.",
        [(name+" · "+str(i+1),[source,photo("Blank",batch,scene,seed,"both3"),
                photo("At end",batch,scene,seed,"late"),photo("Throughout",batch,scene,seed,"joint")])
         for name,scene,source in (
            ("Laugh","laugh",photo("Input","L","kitchen",27012026,"plain")),
            ("Shoulder","shoulder",photo("Input","SF","bakery",31102025,"selfie_twist")),
            ("Below","up",photo("Input","SF","bakery",27012026,"selfie_ceiling")))
         for i,(batch,seed) in enumerate((("XB",900127),("XD",900253),("XD",900437)))])
    yield chapter("decoder","Fine texture","What changed in the final decode?",
        "The same generated latent runs through three decoders. Look at the staircase first. "
        "The HD version buries dark fabric and tread detail. Use the full files to examine texture.",
        "We tested five decoders on nine images. Texture Fix reduced a faint two-pixel alternation "
        "from 0.258 to 0.026 horizontally and 0.292 to 0.019 vertically in grey levels. HD raised the "
        "median near-black fraction on the three stair pictures from 9.38% to 48%. The pattern alone "
        "does not account for a staged appearance.",
        [(name+" · "+str(i+1),
            [photo(c,"VD",scene,seed,"text4" if scene=="stairs" else "text5",stage)
             for c,stage in (("Qwen","scene"),("HD","hd"),("Texture Fix","fix"))])
         for scene,name in reversed(PLACES) for i,seed in enumerate(SEEDS)])
    yield chapter("daylight","Daylight","What changed the colour of the plaza?",
        "Look at the far arch, the sky and the dark patch under the shoes. In the first three sets "
        "Alex is off. Only the depth control changes. In the last three sets, depth guides the opening. "
        "The second column brings in Alex for the last five steps.",
        "With depth, the median pose error fell from 16.5% to 2.5% of the width. The near-black area "
        "rose from 1.55% to 6.92% of the picture. Switching to Alex brought it down to 4.31% and "
        "warmed the picture. These are three seeds at one location. Try the slider under the shoes.",
        [(name+" · "+str(i+1),[photo(t,"UE","plaza",seed,v,"post") for t,v in labels])
         for name,labels in (
             ("Depth",(("Off","colour"),("Half","half"),("Full","scene"))),
             ("Alex",(("Keep depth","break3"),("Switch to Alex","alex"),("Add shadow words","direction"))))
         for i,seed in enumerate(SEEDS)],focus="50% 93%")
    yield chapter("shadow","Light","Look at the shadow between her feet",
        "The dark edge was already present before the identity pass. Changing the exposure alone "
        "reduced the contrast but left the transition unusually abrupt. The third picture also softens isolated edges.",
        "On a 39-column stretch of floor the peak change per row fell from 33.6 levels to 13.4. "
        "The reference measured 13.1. This was tuned on the same boundary. The filter missed the much "
        "stronger edge on two One Take pictures. Leave it off by default.",
        [("Plaza",[photo(c,"SB","plaza",27012026,v,"post") for c,v in
            (("Baseline","neutral"),("Exposure","guided"),("Exposure and edge","guided_edge"))])],
        focus="50% 94%")
    yield chapter("ground","Shadows","A shadow can be dark and still have a soft edge",
        "Compare the direction of the dark patch and the transition between shade and sunlight. "
        "The two rows use different seeds. Zoom in on the tile between the shoes.",
        "On a short stretch of tile the reference changes by about 60 grey levels. The middle "
        "example from an earlier workflow changes by 65 after correction. The two One Take shots "
        "change by 126 across about half the distance. Separate iPhone pictures show even bigger "
        "changes on softer edges. Both the ground material and the height of the object matter.",
        [("Plaza · "+str(i+1),[ref("plaza"),
          photo("Earlier, corrected","SB","plaza",27012026,"guided_edge","post"),
          photo("One Take","RZ","plaza",seed,"both3")])
         for i,seed in enumerate(SEEDS[1:])],focus="48% 91%")
    yield chapter("shoes","Direct sun","Follow the shadows under the shoes",
        "On the left the request asks for afternoon sun from the left. On the right it also "
        "links the light on the clothing to the ground and asks for a shadow to the right. "
        "There is no scene photo. Compare the direction of nearby object shadows.",
        "In the courtyard the added words put the shadow on the requested side in all three "
        "shots. The shoe and the post can still disagree. At the marina even the short request "
        "gave rightward shadows. At the café the chair, feet and storefront overlap.",
        [(name+" · "+str(i+1),[photo(title,"TS",scene,seed,v,"post")
          for title,v in (("Sun from left","short"),("Add shadow direction","linked"))])
         for scene,name in (("courtyard","Courtyard"),("marina","Marina"),("cafe","Café"))
         for i,seed in enumerate((706134,706201,706239))],focus="60% 92%")


CLOSE=(("Window","low",900127),("Rack","shoulder",900127),("Bread","solo",27012026),
       ("Ceiling","tilt",27012026),("Phone","turn",27012026),("Turn","late",13042024))
WIDE=(("Kitchen","kitchen",900127),("Market","market",900127),("Stairs","stairs",13042024),
      ("Plaza","plaza",13042024),("Beach","beach",13042024),("Bakery","bakery",13042024))


def camera_rows():
    return [(name+" · "+str(i+1),[photo(label,b,"bakery",seed,"selfie_"+shot)
            for label,b in (("Original recipe","SF"),("Alex off","OT"),("Alex on","OS"))])
            for shot,name in (("ceiling","View up"),("twist","Shoulder"))
            for i,seed in enumerate(SEEDS)]


TAKES=(("beach","beach","bar"),("plaza","plaza","bridge"),("stairs","skip","marked"))


def browser_examples(root):
    """Include actual UI replays only in the tour. Do not count them as more trials."""
    folder=root/"take-two"
    if not (root/"take-two.html").is_file() or not folder.is_dir():
        return []
    if folder.is_symlink():
        raise ValueError("Check replay folder")
    if not all((folder/(name+".json")).is_file() for _,a,b in TAKES for name in (a,b)):
        return []
    from PIL import Image,ImageChops
    data=[]
    for scene,first,second in TAKES:
        crops=[]
        for variant,name,release in (("normal",first,0),("marked",second,2)):
            path=folder/(name+".json")
            if path.is_symlink():
                raise ValueError("Check browser record")
            proof=json.loads(path.read_text())
            keys=("crop","scene","portrait","light")
            if proof["name"]!=name or set(proof["files"])!=set(keys):
                raise ValueError("Check browser proof")
            outputs={}
            for key in keys:
                file=folder/f"{name}-{key}.png"
                if file.is_symlink() or sha(file)!=proof["files"][key]:
                    raise ValueError("Check browser PNG")
                outputs[key]=file.relative_to(root).as_posix()
                with Image.open(file) as im:
                    if im.size!=((1024,1280) if key in ("scene","crop") else (1080,1350)):
                        raise ValueError("Unexpected browser size")
                    if key=="crop":
                        crops.append(im.convert("RGB"))
                    if key=="light":
                        graph=json.loads(im.info["prompt"])
                        values=[graph[n]["inputs"][field] for n,field in (
                            ("202","request"),("204","value"),("203","reference_steps"),
                            ("739","earlier_by"),("69","denoise"))]
                        if values!=["",SEEDS[0],5,release,.15]:
                            raise ValueError("Check Take Two settings")
            data.append(dict(batch="Browser",scene=scene,seed=SEEDS[0],variant=variant,
                             outputs=outputs,digests=proof["files"]))
        if ImageChops.difference(*crops).getbbox():
            raise ValueError("Take Two crops differ")
    return data


def collect(data):
    indexed={}
    for row in data:
        if row.get("batch")=="archive":
            continue
        key=tuple(str(row[k]) for k in ("batch","scene","seed","variant"))
        if key in indexed:
            raise ValueError(f"Duplicate gallery example {key}")
        indexed[key]=row
    selected=[]
    for page in catalogue():
        groups=[]
        rows=page.pop("rows")
        for title,items in rows:
            files=[]
            for tag,key,stage in items:
                row=indexed.get(key)
                if row is None or stage not in row["outputs"]:
                    break
                files.append(dict(label=tag,batch=key[0],scene=key[1],seed=key[2],
                                  variant=key[3],stage=stage,path=row["outputs"][stage],
                                  sha=row["digests"][stage]))
            if len(files)==len(items):
                groups.append(dict(title=title,items=files))
        # A chapter's text describes all of its examples, including failed cases.
        # Never publish a partial selection as though the omissions had succeeded.
        if groups and len(groups)==len(rows):
            selected.append(dict(**page,groups=groups))
    return selected


def write_briefing(root,data):
    from shade_gallery import shade_examples
    pages=collect([*data,*browser_examples(root),*shade_examples(root,SEEDS[0])])
    if not pages:
        return 0
    values=dict(pages=pages,library=(root/"library/index.html").is_file())
    payload=json.dumps(values,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    html=Path(__file__).with_suffix(".html").read_text().replace("/*DATA*/null",payload)
    out=root/"findings.html"
    if out.is_symlink() or (out.exists() and "alexlab-evidence" not in out.read_text()):
        raise FileExistsError(out)
    with tempfile.NamedTemporaryFile("w",dir=root,delete=False,encoding="utf-8") as file:
        file.write(html)
        temp=Path(file.name)
    temp.replace(out)
    return len(pages)
