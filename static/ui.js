"use strict";
const $ = s => document.querySelector(s);
const main = $("#main"), dialog = $("#dialog"), form = $("#form");
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const btn = (id,text,primary=false) => `<button type="button" id="${id}" class="${primary?'primary':''}">${esc(text)}</button>`;
const heading = (title,actions="") => `<div class="heading"><h1>${esc(title)}</h1>${actions}</div>`;
const empty = text => `<p class="empty">${esc(text)}</p>`;
const check = (name,label,on) => `<label><input name="${name}" type="checkbox" ${on?'checked':''}> ${label}</label>`;
const field = (name,label,value="",extra="") => `<label>${label}<input name="${name}" value="${esc(value)}" ${extra}></label>`;
const option = (id,label,selected) => `<option value="${esc(id)}" ${selected?'selected':''}>${esc(label)}</option>`;
const asset = id => lib.assets.find(a=>a.id===id);
const item = id => lib.items.find(i=>i.id===id);
const kinds = {photo:"Ảnh",video:"Video",audio:"Nhạc"};
let lib, current, submitModal, noticeTimer;
let assetFilter="all";

function notice(message) {
  clearTimeout(noticeTimer);
  $("#notice").textContent=message;
  $("#notice").hidden=false;
  noticeTimer=setTimeout(()=>$("#notice").hidden=true,6500);
}

async function request(action, options) {
  const response=await fetch("/api/"+action,{method:"POST",...options});
  if(!response.ok) {
    const error=await response.json().catch(()=>({}));
    throw Error(error.error || "Không lưu được thay đổi.");
  }
  return ["download","profiles"].includes(action) ? response.blob() : response.json();
}
function api(action,data={}) {
  return request(action,{headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
}
function modal(title,fields,submit,callback) {
  $("#fields").innerHTML=`<h2>${title}</h2>${fields}`;
  $("#submit").textContent=submit;
  $("#submit").disabled=false;
  $("#formError").hidden=true;
  submitModal=callback;
  dialog.showModal();
}
$("#cancel").onclick=()=>dialog.close();
form.onsubmit=async event=>{
  event.preventDefault();
  $("#submit").disabled=true;
  $("#cancel").disabled=true;
  $("#formError").hidden=true;
  const original=$("#submit").textContent;
  try {
    await submitModal(new FormData(form));
    dialog.close();
  } catch(err) {
    $("#formError").textContent=err.message;
    $("#formError").hidden=false;
  } finally {
    $("#submit").disabled=false;
    $("#cancel").disabled=false;
    $("#submit").textContent=original;
  }
};
dialog.oncancel=event=>{if($("#cancel").disabled) event.preventDefault();};

function profileFields(labels, data={}) {
  return Object.entries(labels).map(([key,label])=>{
    const name="profile_"+key;
    if(["name","group","maps","page"].includes(key)) {
      return field(name,label,data[key],'maxlength="200"');
    }
    return `<label>${esc(label)}<textarea name="${name}" rows="2" maxlength="1500">${esc(data[key])}</textarea></label>`;
  }).join("");
}
function readProfile(form, labels) {
  return Object.fromEntries(Object.keys(labels).map(key=>[key,form.get("profile_"+key)]));
}
function references(id) {
  return lib.assets.filter(a=>a.item===id && a.reference && a.rights);
}
function examples(id) {
  const refs=references(id);
  if(!refs.length) return "";
  return `<div class="samples">${refs.map(a=>thumbnail(a)).join("")}</div>`;
}
function menuForm(dish={}) {
  modal(dish.id?"Sửa món":"Thêm món",
    field("name","Tên món",dish.name,'maxlength="80" required')+
    field("price","Giá nội bộ (đồng, có thể bỏ trống)",dish.price,'type="number" min="0" max="999999999999" step="1"')+
    field("unit","Đơn vị bán",dish.unit??"phần",'maxlength="24" required')+
    check("active","Còn bán",dish.active??true)+
    `<details><summary>Hồ sơ món ăn</summary>${profileFields(lib.dish_fields,dish.profile)}
    ${examples(dish.id)}<small>Lưu món rồi thêm ảnh mẫu trong Kho tư liệu.</small></details>`,
    "Lưu món",async f=>{
      const price=f.get("price")==="" ? null : Number(f.get("price"));
      await api("menu",{id:dish.id,rev:dish.rev,profile:readProfile(f,lib.dish_fields),name:f.get("name"),price,unit:f.get("unit"),active:f.has("active")});
      await navigate("menu");
      if(dish.id && price!==dish.price) notice("Nếu đã hẹn bài có giá, hãy kiểm tra lịch trong Meta Business Suite.");
    });
}
function renderMenu() {
  main.innerHTML=heading("Thực đơn",btn("add","Thêm món",true))+`<section class="panel">${
    lib.items.map(i=>`<div class="row"><div><h3>${esc(i.name)}</h3>
    <p>${i.price==null?"Chưa nhập giá":i.price.toLocaleString("vi-VN")+"đ/"+esc(i.unit)} · ${i.active?"Còn bán":"Ngừng bán"}</p></div>
    <div class="actions"><small>${i.profile.group?esc(i.profile.group)+" · ":""}${references(i.id).length} ảnh mẫu</small>
    <button data-sample="${i.id}">Thêm ảnh mẫu</button><button data-item="${i.id}">Sửa món</button></div></div>`).join("") || empty("Bạn có thể đăng ảnh quán ngay cả khi chưa nhập thực đơn.")
  }</section>`;
  $("#add").onclick=()=>menuForm();
  main.querySelectorAll("[data-sample]").forEach(b=>b.onclick=()=>importMedia(+b.dataset.sample));
  main.querySelectorAll("[data-item]").forEach(b=>b.onclick=()=>menuForm(item(+b.dataset.item)));
}

function photoData(file) {
  if(!file.size || file.size>21*1024*1024) throw Error("Hãy chọn một ảnh dưới 21 MB.");
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(reader.result.split(",")[1]);
    reader.onerror=()=>reject(Error("Không đọc được ảnh."));
    reader.readAsDataURL(file);
  });
}
const imageTypes="image/jpeg,image/png,image/webp";
function dishOptions(selected,activeOnly) {
  return option("","Không gắn món",!selected)+lib.items.filter(i=>!activeOnly||i.active)
    .map(i=>option(i.id,i.name,i.id===selected)).join("");
}
function poster(a) { return "/"+a.file.replace(/\.[^.]+$/, ".jpg"); }
function thumbnail(a) {
  if(a.kind==="video") return `<img class="thumb" loading="lazy" alt="Khung hình" src="${poster(a)}">`;
  if(a.kind==="audio") return '<div class="music">♫</div>';
  return `<img class="thumb" loading="lazy" alt="${esc(a.source)}" src="/${a.file}">`;
}
function importMedia(dishId=null) {
  modal("Nhập tư liệu",`<label>Ảnh, video hoặc nhạc<input required type="file" multiple name="files"
    accept="${imageTypes},.mp4,.mov,.webm,.mp3,.wav,.m4a,.aac"></label>
    <label>Nhóm<select name="category">${lib.categories.map(c=>option(c,c)).join("")}</select></label>
    <label>Món<select name="item">${dishOptions(dishId,false)}</select></label>`+
    check("reference","Ảnh mẫu của món · chỉ để tham chiếu",!!dishId)+
    field("source","Nguồn tư liệu","",'required maxlength="200" placeholder="Ví dụ: Quán tự chụp"')+
    check("rights","Tôi có quyền sử dụng các tệp này",false),"Lưu tư liệu",async f=>{
      const files=f.getAll("files");
      const reference=f.has("reference");
      if(reference && (!+f.get("item") || files.some(file=>!/\.(jpe?g|png|webp)$/i.test(file.name)))) {
        throw Error("Để lưu ảnh mẫu, hãy chọn món và chỉ chọn ảnh JPEG, PNG hoặc WebP.");
      }
      const meta={item:+f.get("item")||null,reference,source:f.get("source"),rights:f.has("rights"),category:f.get("category")};
      for(const [i,file] of files.entries()) {
        $("#submit").textContent=`Đang nhập ${i+1}/${files.length}`;
        try {
          const suffix=file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
          if([".jpg",".jpeg",".png",".webp"].includes(suffix)) {
            await api("asset",{...meta,image:await photoData(file)});
          } else {
            await request("upload",{headers:{"X-Media":encodeURIComponent(JSON.stringify({...meta,suffix}))},body:file});
          }
        } catch(err) {
          form.elements.files.value="";
          await navigate("assets");
          throw Error(`Đã lưu ${i} tệp. ${file.name} • ${err.message} Chọn lại từ tệp này.`);
        }
      }
      assetFilter=reference?"sample":"all";
      await navigate(dishId?"menu":"assets");
    });
}

function classifyPhoto(a) {
  modal("Phân loại ảnh",thumbnail(a)+
    `<label>Món<select name="item">${dishOptions(a.item,false)}</select></label>`+
    check("reference","Ảnh mẫu của món · chỉ để tham chiếu",a.reference)+
    '<small>Đổi món hoặc mục đích sử dụng sẽ yêu cầu duyệt lại bài đang dùng ảnh.</small>',
    "Lưu phân loại",async f=>{
      await api("classify",{id:a.id,previous:[a.item,a.reference],item:+f.get("item")||null,reference:f.has("reference")});
      await navigate("assets");
    });
}
function matchesFilter(a) {
  if(assetFilter==="all") return true;
  return a.reference ? assetFilter==="sample" : a.kind===assetFilter;
}
function renderAssets() {
  main.innerHTML=heading("Kho tư liệu",btn("import","Nhập tư liệu",true))+
    `<div class="actions" id="filters">${Object.entries({all:"Tất cả",...kinds,photo:"Ảnh đăng bài",sample:"Ảnh mẫu"}).map(([key,label])=>
      `<button class="${key===assetFilter?'selected':''}" data-kind="${key}">${label}</button>`).join("")}</div>
    <section class="grid">${lib.assets.filter(matchesFilter).map(a=>
      `<article class="panel tile">
        ${a.kind==="audio"?`<audio controls preload="none" src="/${a.file}"></audio>`:
          a.kind==="video"?`<video class="thumb" controls poster="${poster(a)}" preload="metadata" src="/${a.file}"></video>`:thumbnail(a)}
        <h3>${esc(item(a.item)?.name||a.category)}</h3>
        <small>${a.reference?"Ảnh mẫu":kinds[a.kind]} #${a.id} · ${esc(a.source)}</small>
        <p>${a.rights?"Đã có quyền dùng":"Chờ xác nhận"}</p>
        ${a.kind==="photo"?`<button data-classify="${a.id}">Phân loại</button>`:""}
        <button data-rights="${a.id}">${a.rights?"Thu hồi quyền":"Xác nhận quyền dùng"}</button>
      </article>`).join("")||empty("Nhập ảnh, video hoặc nhạc từ máy để bắt đầu.")}</section>`;
  $("#import").onclick=()=>importMedia();
  main.querySelectorAll("[data-classify]").forEach(b=>b.onclick=()=>classifyPhoto(asset(+b.dataset.classify)));
  main.querySelectorAll("[data-kind]").forEach(b=>b.onclick=()=>{assetFilter=b.dataset.kind;renderAssets();});
  main.querySelectorAll("[data-rights]").forEach(b=>b.onclick=async()=>{
    const a=asset(+b.dataset.rights);
    if(a.rights && !confirm("Thu hồi quyền dùng sẽ yêu cầu duyệt lại các bài liên quan. Tiếp tục?")) return;
    await api("rights",{id:a.id,rights:!a.rights});
    await navigate("assets");
  });
}
function renderSettings() {
  const s=lib.settings;
  main.innerHTML=heading("Hồ sơ quán",`<div class="actions">${btn("openFolder","Mở thư mục")}
    ${btn("exportProfiles","Tải hồ sơ ZIP")}</div>`)+
    `<section class="profile-path"><small>${esc(lib.profile_path)}</small>
    ${btn("sync","Đồng bộ lại")}</section>
    <form id="preferences" class="cols">
    <section class="panel"><h2>Thương hiệu</h2>
    ${profileFields({name:lib.brand_fields.name},s.brand)}
    ${s.logo?`<img class="logo" src="/${s.logo}" alt="Logo quán">`+check("remove","Gỡ logo",false):""}
    <label>Logo góc trên (tùy chọn)<input type="file" name="logo" accept="${imageTypes}"></label>
    <h3>Chân bài</h3>
    ${field("address","Địa chỉ",s.address)}${field("hours","Giờ mở cửa",s.hours)}${field("phone","Điện thoại",s.phone)}
    <details><summary>Khách hàng, dịch vụ và liên kết</summary>
    ${profileFields(Object.fromEntries(Object.entries(lib.brand_fields).filter(([k])=>!["name","voice","prefer","avoid"].includes(k))),s.brand)}
    </details>
    <button class="primary">Lưu cài đặt</button></section>
    <section class="panel"><h2>Phong cách viết</h2>
    ${profileFields({voice:lib.brand_fields.voice,prefer:lib.brand_fields.prefer,avoid:lib.brand_fields.avoid},s.brand)}
    <h2>Mẫu nội dung</h2>
    ${s.templates.map((t,i)=>`<details><summary>${esc(t.name)}</summary>
    <label>Lời dẫn<textarea name="lead${i}" maxlength="800">${esc(t.lead)}</textarea></label>
    <label>Lời mời<textarea name="invite${i}" maxlength="800">${esc(t.invite)}</textarea></label></details>`).join("")}
    </section></form>`;
  $("#preferences").oninput=()=>{
    $("#exportProfiles").disabled=true;
    $("#exportProfiles").title="Lưu cài đặt trước khi tải hồ sơ";
  };
  $("#openFolder").onclick=()=>api("openfolder");
  $("#sync").onclick=async()=>{
    await api("sync");
    $("#syncWarning")?.remove();
    notice("Đã đồng bộ các hồ sơ đã lưu.");
  };
  $("#exportProfiles").onclick=async()=>{
    const link=document.createElement("a");
    link.href=URL.createObjectURL(await api("profiles"));
    link.download="OC11-HoSo.zip";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),60000);
  };
  $("#preferences").onsubmit=async e=>{
    e.preventDefault();
    const f=new FormData(e.target);
    const templates=s.templates.map((_,i)=>({lead:f.get("lead"+i),invite:f.get("invite"+i)}));
    const file=f.get("logo");
    const image=file.size?await photoData(file):null;
    const logoChange=image||f.has("remove")?{image}:{};
    await api("settings",{revision:s.revision,brand:readProfile(f,lib.brand_fields),templates,address:f.get("address"),hours:f.get("hours"),phone:f.get("phone"),...logoChange});
    await navigate("settings");
    notice("Đã lưu cài đặt.");
  };
}
function renderPosts() {
  main.innerHTML=heading("Bài viết",btn("compose","Soạn bài",true))+
    `<section class="panel posts">${lib.posts.map(p=>`<div class="row">
      <div class="identity">${thumbnail(asset(p.asset))}<div><small>${esc(lib.settings.templates[p.topic].name)} · ${p.count} ${kinds[p.kind].toLowerCase()}</small>
      <h3>${esc(p.name||asset(p.asset).category)} · #${p.id}</h3></div></div>
      <div class="actions"><span class="badge">${esc(p.state)}</span><button data-post="${p.id}">Mở bài</button></div>
      </div>`).join("")||empty(lib.assets.length?"Chọn chủ đề và tư liệu cho bài đầu tiên.":"Bắt đầu bằng cách nhập ảnh hoặc video vào kho tư liệu.")}</section>
      <h2 class="section">Gợi ý trong tuần</h2>
      <div class="week">${[["Thứ Ba","Ảnh cận cảnh món ăn",0],["Thứ Năm","Video trong bếp",4],["Thứ Bảy","Hẹn hội bạn tại quán",2]]
        .map(([day,text,topic])=>`<button data-topic="${topic}"><small>${day}</small>${text} ↗</button>`).join("")}</div>`;
  $("#compose").onclick=()=>chooseMedia();
  main.querySelectorAll("[data-topic]").forEach(b=>b.onclick=()=>chooseMedia(+b.dataset.topic));
  main.querySelectorAll("[data-post]").forEach(b=>b.onclick=()=>openPost(+b.dataset.post));
}
function chooseMedia(topic=0,editing=false) {
  let ids=editing?current.ids.filter(id=>asset(id).rights&&!asset(id).reference):[];
  modal(editing?"Đổi món và tư liệu":"Soạn bài Facebook",
    (editing?"":`<label>Chủ đề<select name="topic">${lib.settings.templates.map((t,i)=>option(i,t.name,i===topic)).join("")}</select></label>`)+
    `<label>Món<select name="item">${dishOptions(editing?current.item:null,true)}</select></label>
    <p id="hint" class="muted"></p><div id="picker"></div>`,
    editing?"Dùng lựa chọn này":"Tạo nháp",async f=>{
      const dish=+f.get("item")||null;
      if(editing) {
        const layout=readLayout();
        if(!dish) layout.title=layout.mention=layout.image_price=layout.text_price=false;
        if(ids[0]!==current.ids[0]) {
          layout.start=layout.end=0;
          layout.music=null;
          layout.subtitle="";
          if(asset(ids[0]).kind==="video") layout.ratio="9:16";
        }
        await api("edit",{id:current.id,rev:current.rev,layout,item:dish,ids});
        await openPost(current.id);
      } else {
        const id=await api("create",{topic:+f.get("topic"),item:dish,ids});
        await openPost(id);
      }
    });
  const select=form.elements.item;
  function draw(){
    const available=lib.assets.filter(a=>a.kind!=="audio"&&!a.reference&&a.rights&&(!select.value||!a.item||a.item===+select.value));
    ids=ids.filter(id=>available.some(a=>a.id===id));
    $("#submit").disabled=!ids.length;
    $("#hint").textContent=available.length?"Chọn ảnh theo thứ tự đăng hoặc chọn một video.":"Hãy nhập tư liệu và xác nhận quyền dùng trong kho.";
    $("#picker").innerHTML=available.map(a=>`<button type="button" data-pick="${a.id}" aria-pressed="${ids.includes(a.id)}">
      ${thumbnail(a)}<small>${kinds[a.kind]} · ${esc(a.source)}</small>
      ${ids.includes(a.id)?`<b>${ids.indexOf(a.id)+1}</b>`:""}</button>`).join("");
    $("#picker").querySelectorAll("button").forEach(b=>b.onclick=()=>{
      const id=+b.dataset.pick;
      if(ids.includes(id)) ids=ids.filter(v=>v!==id);
      else if(asset(id).kind==="video"||asset(ids[0])?.kind==="video") ids=[id];
      else ids.push(id);
      draw();
    });
  }
  select.onchange=draw;
  draw();
}


let activeIndex=0, editTimer, dirty=false, saving=Promise.resolve(), busy=false, editVersion=0;
async function navigate(tab) {
  if(busy) return;
  await flushEdits();
  lib=await api("library");
  current=null;
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("active",b.dataset.tab===tab));
  ({posts:renderPosts,assets:renderAssets,menu:renderMenu,settings:renderSettings})[tab]();
  if(lib.profile_error) {
    main.insertAdjacentHTML("afterbegin",`<p class="reason" id="syncWarning">${esc(lib.profile_error)} Vào Cài đặt để đồng bộ lại.</p>`);
  }
}
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>navigate(b.dataset.tab));

async function openPost(id) {
  lib=await api("library");
  current=await api("view",{id});
  activeIndex=0;
  dirty=false;
  if(!current.video && !current.urls.length && !current.problem && current.state==="Nháp") {
    try {
      current=await api("preview",{id,rev:current.rev});
    } catch(err) {
      notice(err.message);
    }
  }
  showPost();
}

function writingNotes(p) {
  const {voice,prefer,avoid}=lib.settings.brand;
  const entries={...item(p.item)?.profile,voice,prefer,avoid};
  const labels={...lib.dish_fields,...lib.brand_fields};
  const notes=Object.entries(entries).filter(([,text])=>text)
    .map(([key,text])=>`<dt>${esc(labels[key])}</dt><dd>${esc(text)}</dd>`).join("");
  const photos=examples(p.item);
  return notes||photos ? `<details class="notes"><summary>Tham khảo khi viết bài</summary>${photos}<dl>${notes}</dl></details>` : "";
}
function editorFields(p) {
  const l=p.layout;
  const source=asset(p.ids[0]);
  return writingNotes(p)+`<label>Lời dẫn<textarea id="lead" rows="3" maxlength="800">${esc(l.lead)}</textarea></label>
    <label>Lời mời khách<textarea id="invite" rows="2" maxlength="800">${esc(l.invite)}</textarea></label>
    ${p.item?`<div class="options">${check("mention","Tên món trong bài",l.mention)}
      ${check("text_price","Giá trong bài",l.text_price)}</div>`:""}
    ${p.video?`<h3>Đoạn video · ${source.duration} giây</h3>
      <div class="options">${field("start","Từ giây",l.start,'type="number" min="0" step="0.01"')}
      ${field("end","Đến giây",l.end||"",'type="number" min="0" step="0.01" placeholder="Hết video"')}</div>
      ${field("subtitle","Chữ trên toàn đoạn",l.subtitle,'maxlength="80"')}
      <label>Nhạc nền<select name="music">${option("","Không dùng nhạc",!l.music)}
      ${lib.assets.filter(a=>a.kind==="audio"&&(a.rights||a.id===l.music))
        .map(a=>option(a.id,a.source+" #"+a.id+(a.rights?"":" (đã thu hồi)"),a.id===l.music)).join("")}</select></label>
      ${check("mute","Tắt âm thanh gốc",l.mute)}`:""}`;
}

function cropFields(p) {
  const ratios=["1:1","4:5","9:16"];
  return `<div class="options"><label>Khung<select id="ratio">${ratios.map(r=>option(r,r,p.layout.ratio===r)).join("")}</select></label>
    ${p.item?check("title","Tên món",p.layout.title)+check("image_price","Giá trên "+(p.video?"video":"ảnh"),p.layout.image_price):""}</div>
    <details id="crop"><summary>Chỉnh vùng cắt</summary>
    <p class="muted">${p.video?"Dùng thanh trượt rồi tạo lại bản xem trước.":"Kéo ảnh để căn khung hoặc dùng thanh trượt."}</p>
    ${[["zoom","Phóng ảnh",100,300],["x","Vị trí ngang",0,100],["y","Vị trí dọc",0,100]].map(([id,label,min,max])=>
      `<label>${label}<input id="${id}" type="range" min="${min}" max="${max}"></label>`).join("")}
    </details>`;
}

function showPost() {
  const p=current, archived=p.state==="Đã đăng";
  main.innerHTML=`<div class="bar">${btn("back","← Bài viết")}${archived?"":btn("replace","Đổi món và tư liệu")}</div>
    ${heading(p.name||lib.settings.templates[p.layout.topic].name,'<span class="badge" id="state"></span>')}
    <p id="reason" class="reason" hidden></p>
    <div class="cols">
      <section class="panel"><h2>Nội dung Facebook</h2><div id="body" class="body"></div>
      ${archived?"":editorFields(p)}<div id="actions" class="actions"></div>
      <small id="reminder" hidden>Nếu đã hẹn bài, hãy sửa hoặc hủy lịch trong Meta Business Suite khi nội dung thay đổi.</small></section>
      <section class="panel"><div id="media"></div><div id="strip"></div>${archived?"":cropFields(p)}</section>
    </div>`;
  $("#back").onclick=()=>navigate("posts");
  if(!archived) {
    $("#replace").onclick=async()=>{
      await flushEdits();
      lib=await api("library");
      chooseMedia(current.layout.topic,true);
    };
    main.querySelectorAll("textarea,input,select").forEach(el=>el.oninput=queueEdit);
    loadCrop();
  }
  updatePreview();
}
function loadCrop() {
  const crop=current.layout.crops[current.ids[activeIndex]];
  for(const k of ["x","y","zoom"]) $("#"+k).value=crop[k];
}
function showMedia() {
  const p=current, url=p.urls[activeIndex];
  const original=asset(p.ids[activeIndex]);
  if(!url && !original.rights) {
    $("#media").textContent="Cần chọn lại tư liệu.";
  } else if(p.video) {
    $("#media").innerHTML=`<video id="preview" controls class="preview"></video>
      <small id="videoStatus">${url?"Bản xuất MP4":"Video gốc · Tạo bản xem trước sau khi chỉnh xong."}</small>`;
    const player=$("#preview"), status=$("#videoStatus");
    if(!url) player.poster=poster(original);
    player.onerror=async()=>{
      player.onerror=null;
      if(!url) {
        status.textContent="Trình duyệt chưa phát được tệp gốc. Hãy tạo bản xem trước.";
        return;
      }
      status.textContent="Đang tạo bản xem tương thích cho trình duyệt…";
      try {
        const fallback=await api("browsercopy",{id:p.id,rev:p.rev});
        if(!player.isConnected) return;
        player.onerror=()=>status.textContent="Hãy mở lại bằng trình duyệt hỗ trợ MP4.";
        player.src=fallback;
        status.textContent="Bản xem nhẹ · Tệp tải về là MP4.";
      } catch(err) {
        status.textContent=err.message;
      }
    };
    player.src=url||"/"+original.file;
  } else {
    $("#media").innerHTML=`<img id="preview" class="preview" alt="Ảnh ${activeIndex+1}" src="${url||'/'+original.file}">`;
    if(p.state!=="Đã đăng") enableDrag();
  }
  $("#strip").innerHTML=p.urls.length<2?"":p.urls.map((src,i)=>
    `<button data-index="${i}" aria-pressed="${i===activeIndex}"><img alt="Ảnh ${i+1}" src="${src}"></button>`).join("");
  $("#strip").querySelectorAll("button").forEach(b=>b.onclick=async()=>{
    await flushEdits();
    activeIndex=+b.dataset.index;
    if(current.state!=="Đã đăng") loadCrop();
    showMedia();
  });
}
function enableDrag(){
  const img=$("#preview");
  img.draggable=false;
  img.onpointerdown=start=>{
    if(busy||start.button!==0) return;
    img.setPointerCapture(start.pointerId);
    const x=+$("#x").value, y=+$("#y").value;
    img.onpointermove=e=>{
      $("#x").value=x-(e.clientX-start.clientX)*100/img.clientWidth;
      $("#y").value=y-(e.clientY-start.clientY)*100/img.clientHeight;
    };
    img.onlostpointercapture=()=>{
      img.onpointermove=null;
      if(x!==+$("#x").value||y!==+$("#y").value) queueEdit();
    };
  };
}
function updatePreview() {
  const p=current;
  showMedia();
  $("#body").textContent=p.body;
  $("#state").textContent=p.state;
  $("#reason").textContent=p.problem||p.reason;
  $("#reason").hidden=!p.problem&&!p.reason;
  $("#reminder").hidden=p.state!=="Đã duyệt";
  const actions=$("#actions");
  if(p.state==="Đã đăng") {
    actions.innerHTML=btn("duplicate","Nhân bản thành nháp",true);
    $("#duplicate").onclick=()=>perform("duplicate");
  } else if(p.state==="Nháp") {
    const action=p.urls.length?"approve":"preview";
    actions.innerHTML=btn(action,action==="approve"?"Duyệt bài":"Tạo bản xem trước",true);
    $("#"+action).disabled=!!p.problem;
    $("#"+action).onclick=()=>perform(action);
  } else {
    const label=p.video?"Tải video":p.ids.length>1?"Tải album ZIP":"Tải ảnh";
    actions.innerHTML=btn("copy","Sao chép nội dung",true)+btn("download",label)+btn("publish","Xác nhận đã đăng");
    for(const action of ["copy","download","publish"]) $("#"+action).onclick=()=>perform(action);
  }
}
function readLayout() {
  const l=current.layout;
  const value=name=>main.querySelector('[name="'+name+'"]')?.value||"";
  const on=name=>!!main.querySelector('[name="'+name+'"]')?.checked;
  const crop={x:+$("#x").value,y:+$("#y").value,zoom:+$("#zoom").value};
  return {...l,lead:$("#lead").value,invite:$("#invite").value,ratio:$("#ratio").value,
    title:on("title"),image_price:on("image_price"),text_price:on("text_price"),mention:on("mention"),
    crops:{...l.crops,[current.ids[activeIndex]]:crop},
    start:+value("start"),end:+value("end"),music:+value("music")||null,mute:on("mute"),subtitle:value("subtitle")};
}
function queueEdit(){
  editVersion++;
  dirty=true;
  clearTimeout(editTimer);
  $("#actions").textContent="Đang lưu thay đổi…";
  $("#state").textContent="Nháp";
  editTimer=setTimeout(flushEdits,400);
}
function flushEdits(){
  clearTimeout(editTimer);
  if(!dirty) return saving;
  dirty=false;
  const layout=readLayout(), version=editVersion, key=current.id;
  saving=saving.catch(err=>notice(err.message)).then(async()=>{
    if(current?.id!==key || version!==editVersion) return;
    const {id,item,ids,rev}=current;
    try {
      await api("edit",{id,rev,item,ids,layout});
      current=await api("view",{id});
      if(!current.video && !current.problem && !current.urls.length && version===editVersion) {
        current=await api("preview",{id,rev:current.rev});
      }
      if(version===editVersion) updatePreview();
    } catch(err) {
      editVersion++;
      await openPost(id);
      notice(err.message);
    }
  });
  return saving;
}
async function perform(action) {
  if(busy) return;
  const {id,rev}=current;
  if(action==="publish"&&!confirm("Bạn xác nhận bài này đã xuất hiện trên Page Ốc 11?")) return;
  busy=true;
  const controls=[...main.querySelectorAll("input,button,select,textarea")];
  controls.forEach(el=>el.disabled=true);
  if(action==="preview") $("#actions").textContent="Đang dựng bản xem trước…";
  try {
    const result=await api(action,{id,rev,confirmed:action==="publish"});
    if(action==="copy"){
      await navigator.clipboard.writeText(result);
      notice("Đã sao chép nội dung.");
    } else if(action==="download"){
      const a=document.createElement("a");
      a.href=URL.createObjectURL(result);
      a.download="oc11-bai-"+id+(current.video?".mp4":current.ids.length>1?".zip":".jpg");
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),60000);
    } else if(action==="preview"){
      current=result;
      updatePreview();
    } else await openPost(action==="duplicate"?result:id);
  } catch(err) {
    await openPost(id);
    notice(err.message);
  } finally {
    controls.forEach(el=>el.disabled=false);
    busy=false;
  }
}
window.addEventListener("beforeunload",e=>{
  if(busy||dirty||$("#actions")?.textContent==="Đang lưu thay đổi…"){e.preventDefault();e.returnValue="";}
});
window.addEventListener("unhandledrejection",e=>notice(e.reason?.message||"Chưa hoàn tất thao tác."));
navigate("posts");
