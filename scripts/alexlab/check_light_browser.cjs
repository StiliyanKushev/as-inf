/* Check the real frontend export, sliders and saved images in a private local
   ComfyUI. Requires playwright-core and an installed Chromium. Output stays
   local, including screenshots of the reference. No queueing without --run. */
const {chromium}=require("playwright-core");
const fs=require("node:fs");
const path=require("node:path");
const equal=require("node:util").isDeepStrictEqual;
const [folder,name,flag]=process.argv.slice(2);
if(!folder || !/^(default|plain|sunset|smile|leaves|sofa|take|takeold|empty|marked|unmarked|stairs|plaza|beach|skip|alone|aloneold|clear|bar|bridge|edit|follow)$/.test(name) ||
   (flag!==undefined && flag!=="--run") || process.argv.length>5){
    throw Error("Usage: node check_light_browser.cjs REPLAY_FOLDER CASE [--run]");
}
process.umask(0o077);
const port=process.env.ALEX_CHECK_PORT||"18319";
if(!["18319","18323"].includes(port))throw Error("Check the local test port");
const origin="http://127.0.0.1:"+port;
const base=path.join(path.resolve(folder),name);
const run=flag==="--run";
const stem=base+(run?".run":".inspect");
if(run && (fs.existsSync(stem+".json") || fs.existsSync(stem+".id"))){
    throw Error("Check the existing job in the replay directory before running another");
}
const options={headless:true};
if(process.env.ALEX_CHROMIUM) options.executablePath=process.env.ALEX_CHROMIUM;
const read=file=>JSON.parse(fs.readFileSync(file,"utf8"));
const ui=read(base+".json");
const expected=read(base+".api.json");

async function get(page,url){
    const r=await page.request.get(origin+url);
    if(!r.ok())throw Error("Read "+url+" failed with "+r.status());
    return r.json();
}

function check(graph){
    const keys=new Set([...Object.keys(expected),...Object.keys(graph)]);
    const errors=[];
    for(const id of keys){
        const {class_type,inputs:raw}=graph[id]||{};
        const inputs={...raw};
        if(["236","237","758"].includes(id))delete inputs.rgthree_comparer;
        const want=expected[id];
        if(!want || want.class_type!==class_type){errors.push([id,class_type]);continue;}
        for(const k of new Set([...Object.keys(want.inputs),...Object.keys(inputs)])){
            if(id==="200" && /^crop_[xywh]$/.test(k) && Number.isFinite(inputs[k]) &&
                Math.abs(want.inputs[k]-inputs[k])<1e-12)continue;
            if(!equal(want.inputs[k],inputs[k]))errors.push([id,k]);
        }
    }
    if(errors.length)throw Error("Check export "+JSON.stringify(errors.slice(0,25)));
}

// Exercise the off-centre crop in the private sofa test without submitting
// another generation. A fresh preview URL must not overwrite the selection.
async function checkCrop(page){
    const saved=expected["200"].inputs;
    await page.evaluate(async()=>{
        const n=app.graph.getNodeById(200);
        const img=n.imgs[0];
        const url=new URL(img.src);
        url.searchParams.set("rand","reload-same-file");
        img.src=url.href;
        await img.decode();
        n.setDirtyCanvas(true,true);
    });
    await page.waitForTimeout(500);
    check(await page.evaluate(async()=>(await app.graphToPrompt()).output));
    const file="alexlab_check_sunset.png";
    await page.evaluate(async file=>{
        const n=app.graph.getNodeById(200);
        const widget=n.widgets.find(w=>w.name==="image");
        widget.value=file;
        await widget.callback(file);
        n.setDirtyCanvas(true,true);
    },file);
    await page.waitForFunction(file=>{
        const n=app.graph.getNodeById(200);
        return n.imgs?.[0]?.naturalWidth===915 && n.imgs[0].src.includes(file) &&
            n.__lirc?.lastKey?.includes(file);
    },file,{timeout:5500});
    const box=await page.evaluate(async()=>(await app.graphToPrompt()).output["200"].inputs);
    if(box.image!==file || box.crop_h===saved.crop_h || Math.abs(box.crop_w-1)>1e-10 ||
       Math.abs(box.crop_h-915/1184/.8)>1e-10 || Math.abs(box.crop_y-(1-box.crop_h)/2)>1e-10){
        throw Error("Image changed without a fresh centred crop");
    }
    console.log("Kept saved crop on reload and reset on new selection");
}

async function live(browser){
    const page=await browser.newPage({viewport:{width:1770,height:1010}});
    const problems=[];
    page.on("pageerror",err=>problems.push(err.message.slice(0,130)));
    await page.goto(origin+"/");
    await page.waitForFunction(()=>window.app?.graph?.getNodeById &&
        window.app.graphToPrompt && window.LiteGraph?.registered_node_types?.ASInfTakePrompt,
        undefined,{timeout:27500});
    await page.evaluate(async({ui,name})=>{
        const missing=ui.nodes.map(n=>n.type).filter(k=>!(k in LiteGraph.registered_node_types));
        if(missing.length)throw Error("Missing "+[...new Set(missing)]);
        await app.loadGraphData(ui,true,true,"check_light_"+name);
    },{ui,name});
    await page.waitForTimeout(1450);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(520);
    if(await page.getByText("Templates",{exact:true}).isVisible().catch(()=>false)){
        await page.mouse.click(1545,125);
        await page.waitForTimeout(410);
    }
    const api=await page.evaluate(async()=>(await app.graphToPrompt()).output);
    fs.writeFileSync(stem+".export.json",JSON.stringify(api));
    await page.screenshot({path:stem+"-graph.png"});
    check(api);
    if(problems.length)throw Error(JSON.stringify(problems));
    console.log("Export OK",name,Object.keys(api).length);
    if(!run){
        if(name==="sofa")await checkCrop(page);
        if(problems.length)throw Error(JSON.stringify(problems));
        return;
    }
    const queue=await get(page,"/queue");
    if(queue.queue_pending.length||queue.queue_running.length)throw Error("Busy queue");
    const next=page.waitForResponse(r=>r.request().method()==="POST"&&
        /\/prompt$/.test(r.url()),{timeout:19000});
    await page.evaluate(async()=>{await app.queuePrompt(0,1)});
    const submitted=await next;
    if(!submitted.ok())throw Error("HTTP "+submitted.status()+" "+(await submitted.text()).slice(0,226));
    const {prompt_id:job,node_errors}=await submitted.json();
    fs.writeFileSync(stem+".id",job,{flag:"wx"});
    console.log("Submitted",name,job);
    if(Object.keys(node_errors||{}).length)throw Error("Node errors "+Object.keys(node_errors));
    const end=Date.now()+650000;
    let row;
    while(Date.now()<end){
        await page.waitForTimeout(1750);
        row=(await get(page,"/history/"+job))[job];
        if(row)break;
    }
    if(!row?.status?.completed || row.status.status_str!=="success"){
        throw Error("Job needs inspection "+job+" "+(row?.status?.status_str||"timeout"));
    }
    check(row.prompt[2]);
    const o=row.outputs;
    const review={name,job,scene:o["228"]?.images,portrait:o["322"]?.images,light:o["99"]?.images,
        text:[o["222"],o["321"]],compare:{}};
    if(expected["739"]){
        if(!o["744"]?.text?.[0])throw Error("Missing schedule description");
        review.steps=o["744"].text[0];
    }
    if(expected["757"]){
        if(o["757"]?.images?.length!==1 || !o["759"]?.text?.[0])throw Error("Missing shade output");
        review.shade=o["757"].images;
        review.status=o["759"].text[0];
    }
    for(const field of ["scene","portrait","light"]){
        if(review[field]?.length!==1)throw Error("Missing "+field);
    }
    if(expected["236"]){
        for(const id of ["236","237","758"].filter(id=>expected[id])){
            const a=o[id]?.a_images,b=o[id]?.b_images;
            if(a?.length!==1||b?.length!==1)throw Error("Missing comparison "+id);
            review.compare[id]={a,b};
        }
    }
    fs.writeFileSync(stem+".json",JSON.stringify(review),{flag:"wx"});
    await page.waitForTimeout(2300);
    await page.keyboard.press("Escape");
    await page.mouse.move(42,748);
    await page.waitForTimeout(460);
    await page.screenshot({path:stem+"-default.png"});
    for(const id of Object.keys(review.compare)){
        const position=await page.evaluate(id=>{
            const n=app.graph.getNodeById(Number(id));
            const e=app.canvas.ds;
            const r=app.canvas.canvas.getBoundingClientRect();
            return [r.left+(n.pos[0]+n.size[0]*.5+e.offset[0])*e.scale,
                    r.top+(n.pos[1]+n.size[1]*.5+e.offset[1])*e.scale];
        },id);
        await page.mouse.move(...position);
        await page.waitForTimeout(540);
        await page.screenshot({path:stem+"-"+id+".png"});
    }
    if(problems.length)throw Error(JSON.stringify(problems));
    console.log("Saved",name,review.light[0].filename);
}

(async()=>{
    const b=await chromium.launch(options);
    try{await live(b);}finally{await b.close();}
})().catch(err=>{console.error(err.message.slice(0,390));process.exitCode=1;});
