"use strict";
const $ = s => document.querySelector(s);
const main = $("#main"), dialog = $("#dialog"), form = $("#form");
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const tag = (name, text) => "<"+name+">"+esc(text)+"</"+name+">";
const btn = (id,text,primary=false) => '<button id="'+id+'" class="'+(primary?'primary':'')+'">'+esc(text)+'</button>';
const options = (rows, label) => rows.map(r=>'<option value="'+r.id+'">'+esc(label(r))+'</option>').join("");
const empty = text => '<p class="empty">'+esc(text)+'</p>';
const money = n => new Intl.NumberFormat("vi-VN").format(n)+"đ";
const heading = (title,actions="") => '<div class="heading">'+tag("h1",title)+actions+'</div>';
let lib, current, tab="posts", submitModal, noticeTimer, editTimer, pending=Promise.resolve(), dirty=false, changeSerial=0;
function notice(message) {
  clearTimeout(noticeTimer);
  $("#notice").textContent=message;
  $("#notice").hidden=false;
  noticeTimer=setTimeout(()=>$("#notice").hidden=true,6500);
}
async function api(action,data={}) {
  const res=await fetch("/api/"+action,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const value=await res.json();
  if(!res.ok) throw Error(value.error || "Không lưu được thay đổi.");
  return value;
}
function modal(title,fields,submit,callback) {
  $("#fields").innerHTML=tag("h2",title)+fields+'<p class="reason" id="formError" role="alert" hidden></p>';
  $("#submit").textContent=submit;
  submitModal=callback;
  dialog.showModal();
}
$("#cancel").onclick=()=>dialog.close();
form.onsubmit=async e=>{
  e.preventDefault(); $("#submit").disabled=true;
  try {await submitModal(new FormData(form));dialog.close();}
  catch(err){$("#formError").textContent=err.message;$("#formError").hidden=false;}
  finally{$("#submit").disabled=false;}
};
async function imageData(file) {
  if(!file.size || file.size>21*1024*1024) throw Error("Hãy chọn một ảnh dưới 21 MB.");
  return new Promise((resolve,reject)=>{
    const r=new FileReader();
    r.onload=()=>resolve(r.result.split(",")[1]);
    r.onerror=()=>reject(Error("Không đọc được ảnh."));
    r.readAsDataURL(file);
  });
}
const fileInput='<label>Tệp ảnh<input required type="file" name="file" accept="image/jpeg,image/png,image/webp"></label>';
const check=(name,label,checked)=>'<label><input name="'+name+'" type="checkbox" '+(checked?'checked':'')+'> '+label+'</label>';
function menuForm(item={}) {
  modal(item.id?"Sửa món":"Thêm món",'<label>Tên món<input name="name" maxlength="80" required value="'+esc(item.name)+'"></label>'+
    '<label>Giá (VND)<input type="number" min="0" max="999999999999" step="1" required name="price" value="'+esc(item.price)+'"></label>'+
    '<label>Đơn vị bán<input name="unit" maxlength="24" required value="'+esc(item.unit??"phần")+'"></label>'+check("active","Còn bán",item.active??true),"Lưu món",async f=>{
      const price=Number(f.get("price"));
      await api("menu",{id:item.id,name:f.get("name"),price,unit:f.get("unit"),active:f.has("active")});
      await navigate("menu");
      if(item.id && price!==item.price) notice("Giá đã đổi. Nếu đã hẹn bài, hãy sửa hoặc hủy lịch trong Meta Business Suite.");
    });
}
function renderMenu(){
  main.innerHTML=heading("Thực đơn",btn("add","Thêm món",true))+'<section class="panel">'+(lib.items.map(i=>'<div class="row"><div>'+tag("h3",i.name)+tag("p",money(i.price)+"/"+i.unit+" · "+(i.active?"Còn bán":"Ngừng bán"))+'</div><button data-item="'+i.id+'">Sửa món</button></div>').join("")||empty("Thêm món đầu tiên để lưu giá và đơn vị bán."))+'</section>';
  $("#add").onclick=()=>menuForm();
  main.querySelectorAll("[data-item]").forEach(b=>b.onclick=()=>menuForm(lib.items.find(i=>i.id===Number(b.dataset.item))));
}
function renderAssets(){
  main.innerHTML=heading("Thư viện ảnh",btn("import","Nhập ảnh món",true))+'<section class="panel bar"><div>'+tag("h2","Logo quán")+(lib.logo?'<img class="logo" alt="Logo hiện tại" src="/'+lib.logo+'">':tag("p","Chọn logo để ghép vào ảnh bài viết."))+'</div>'+btn("logo",lib.logo?"Thay logo":"Lưu logo")+'</section><section class="section grid">'+lib.assets.map(a=>'<article class="panel"><img class="thumb" alt="Ảnh món" src="/'+a.file+'">'+tag("h3",lib.items.find(i=>i.id===a.item).name)+tag("p",a.source)+tag("small",a.rights?"Đã xác nhận quyền dùng":"Chưa xác nhận quyền dùng")+'<div class="section"><button data-rights="'+a.id+'">'+(a.rights?"Thu hồi quyền":"Xác nhận quyền dùng")+'</button></div></article>').join("")+'</section>';
  $("#logo").onclick=()=>modal("Logo quán",fileInput,"Lưu logo",async f=>{await api("logo",{image:await imageData(f.get("file"))});await navigate("assets");});
  $("#import").onclick=()=>{
    if(!lib.items.length){notice("Hãy thêm món trong Thực đơn trước.");return;}
    modal("Nhập ảnh món",'<label>Món<select name="item">'+options(lib.items,i=>i.name)+'</select></label>'+fileInput+'<label>Nguồn ảnh<input required maxlength="200" name="source" placeholder="Ví dụ: Quán tự chụp"></label>'+check("rights","Tôi xác nhận có quyền sử dụng ảnh này",false),"Lưu ảnh",async f=>{
      await api("asset",{item:Number(f.get("item")),source:f.get("source"),rights:f.has("rights"),image:await imageData(f.get("file"))});await navigate("assets");
    });
  };
  main.querySelectorAll("[data-rights]").forEach(b=>b.onclick=async()=>{
    const a=lib.assets.find(a=>a.id===Number(b.dataset.rights));
    await api("rights",{id:a.id,rights:!a.rights});await navigate("assets");
  });
}
function startDraft(){
  const items=lib.items.filter(i=>i.active);
  modal("Soạn bài Facebook",'<label>Món còn bán<select required name="item">'+options(items,i=>i.name+" · "+money(i.price)+"/"+i.unit)+'</select></label><label>Ảnh có quyền sử dụng<select required name="asset"></select></label><div id="chosen"></div><p id="hint" class="muted"></p>',"Tạo nháp",async f=>{
    const id=await api("create",{item:Number(f.get("item")),asset:Number(f.get("asset"))});await openPost(id);
  });
  const item=form.elements.namedItem("item"), asset=form.elements.namedItem("asset");
  function showPhoto(){
    const a=lib.assets.find(a=>a.id===Number(asset.value));
    $("#chosen").innerHTML=a?'<img class="thumb" alt="Ảnh đã chọn" src="/'+a.file+'">':"";
  }
  function choices(){
    asset.innerHTML=options(lib.assets.filter(a=>a.item===Number(item.value)&&a.rights),a=>a.source+" · #"+a.id);
    $("#hint").textContent=!items.length?"Thêm món còn bán trong Thực đơn.":!asset.value?"Nhập ảnh và xác nhận quyền dùng trong Thư viện ảnh.":!lib.logo?"Lưu logo quán trong Thư viện ảnh.":"";
    $("#submit").disabled=!asset.value||!lib.logo;
    showPhoto();
  }
  asset.onchange=showPhoto;item.onchange=choices;choices();
}
dialog.addEventListener("close",()=>$("#submit").disabled=false);
function renderPosts(){
  main.innerHTML=heading("Bài viết",btn("compose","Soạn bài",true))+'<section class="panel">'+(lib.posts.map(p=>'<div class="row"><div><small>Bài #'+p.id+'</small>'+tag("h3",p.name)+'</div><div class="actions"><span class="badge">'+esc(p.state)+'</span><button data-post="'+p.id+'">Mở bài</button></div></div>').join("")||empty("Chưa có bài viết. Thêm món, nhập ảnh và lưu logo để soạn bài đầu tiên."))+'</section>';
  $("#compose").onclick=startDraft;
  main.querySelectorAll("[data-post]").forEach(b=>b.onclick=()=>openPost(Number(b.dataset.post)));
}
async function navigate(to){
  await flushEdits();
  lib=await api("library");current=null;tab=to;
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("active",b.dataset.tab===tab));
  ({posts:renderPosts,assets:renderAssets,menu:renderMenu})[tab]();
}
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>navigate(b.dataset.tab));
async function openPost(id){
  current=await api("view",{id});dirty=false;showPost();
}
const slider=(key,label,min,max)=>'<label>'+label+'<input type="range" id="'+key+'" min="'+min+'" max="'+max+'" value="'+current.layout[key]+'"></label>';
function showPost(){
  const p=current, archived=p.state==="Đã đăng";
  main.innerHTML=btn("back","← Bài viết")+heading(p.facts.name,'<span class="badge" id="state">'+p.state+'</span>')+'<p id="reason" class="reason" hidden></p><div class="cols"><section class="panel">'+tag("h2","Nội dung Facebook")+'<div id="body" class="body"></div>'+
    (archived?"":'<label>Lời dẫn<textarea id="lead" rows="2" maxlength="800">'+esc(p.layout.lead)+'</textarea></label><label>Lời mời khách<textarea id="invite" rows="2" maxlength="800">'+esc(p.layout.invite)+'</textarea></label>')+
    '</section><section class="panel">'+tag("h2","Ảnh xem trước")+'<img id="preview" class="preview" alt="Bản JPEG vuông có logo quán">'+
    (archived?"":'<details><summary>Chỉnh vùng cắt và chữ trên ảnh</summary>'+slider("zoom","Phóng ảnh",100,300)+slider("x","Vị trí ngang",0,100)+slider("y","Vị trí dọc",0,100)+check("overlay","Hiện tên món và giá kèm đơn vị",p.layout.overlay)+'</details>')+'</section></div><div class="actions" id="actions"></div>';
  $("#back").onclick=()=>navigate("posts");
  if(!archived) main.querySelectorAll("textarea,input").forEach(el=>el.oninput=queueEdit);
  updatePreview();
}
function updatePreview(){
  const p=current;
  $("#preview").src="data:image/jpeg;base64,"+p.jpeg; $("#body").textContent=p.body;
  $("#state").textContent=p.state;$("#reason").textContent=p.reason;$("#reason").hidden=!p.reason;
  const actions=$("#actions");actions.innerHTML="";
  if(p.state==="Đã đăng")return;
  if(p.state==="Nháp"){
    actions.innerHTML=btn("approve","Duyệt bài",true);
    $("#approve").disabled=!p.facts.active||!p.facts.rights;
    $("#approve").onclick=()=>perform("approve");
  }else{
    actions.innerHTML=btn("copy","Sao chép nội dung",true)+btn("download","Tải ảnh")+btn("publish","Xác nhận đã đăng");
    for(const action of ["copy","download","publish"]) $("#"+action).onclick=()=>perform(action);
  }
}
function readLayout(){
  return {lead:$("#lead").value,invite:$("#invite").value,x:+$("#x").value,y:+$("#y").value,zoom:+$("#zoom").value,overlay:formOverlay().checked};
}
const formOverlay=()=>main.querySelector('[name="overlay"]');
function queueEdit(){
  dirty=true;changeSerial++;clearTimeout(editTimer);
  $("#actions").textContent="Đang lưu thay đổi…";$("#state").textContent="Nháp";
  editTimer=setTimeout(()=>flushEdits(),280);
}
function flushEdits(){
  clearTimeout(editTimer);
  if(!dirty)return pending;
  dirty=false;
  const id=current.id, layout=readLayout(), serial=changeSerial;
  pending=pending.then(async()=>{
    try{
      await api("edit",{id,rev:current.rev,...layout});
      current=await api("view",{id});
      if(changeSerial===serial)updatePreview();
    }catch(err){
      await openPost(id);notice(err.message);
    }
  });
  return pending;
}
window.addEventListener("beforeunload",e=>{if(dirty||$("#actions")?.textContent==="Đang lưu thay đổi…"){e.preventDefault();e.returnValue="";}});
async function perform(action){
  const {id,rev}=current;
  if(action==="publish"&&!confirm("Bạn xác nhận bài này đã xuất hiện trên Page Ốc 11?"))return;
  try{
    const result=await api(action,{id,rev,confirmed:action==="publish"});
    if(action==="copy"){await navigator.clipboard.writeText(result);notice("Đã sao chép nội dung.");}
    else if(action==="download"){
      const a=document.createElement("a");a.href="data:image/jpeg;base64,"+result;a.download="oc11-bai-"+id+".jpg";a.click();notice("Đã tải ảnh JPEG.");
    }else await openPost(id);
  }catch(err){await openPost(id);notice(err.message);}
}
window.addEventListener("unhandledrejection",e=>notice(e.reason?.message||"Chưa hoàn tất thao tác."));
navigate("posts");
