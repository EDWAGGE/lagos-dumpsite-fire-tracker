(function(){
"use strict";
// ---- assumptions (all shown on the page under "Where the numbers come from") ----
var A={
  litresPerKwh:0.7,       // small generator, partial load
  sunHours:4, losses:0.22,// Lagos, cable/heat/inverter losses
  nightShare:0.6,         // share of daily energy used after dark
  batteryUsable:0.9,      // lithium depth of discharge
  panelPerW:280,          // naira per watt
  batteryPerKwh:50000,    // 9.6kWh lithium = 480,000
  inverterPerKva:150000,  // 5kVA ~ 750,000
  inverterMin:200000, batteryMinKwh:2.4,
  installShare:0.15, installMin:100000,
  generatorShareKept:0.10 // generator still covers 10%
};
var APPLIANCES=[
 {id:"fan",name:"Fan",sub:"70 W",w:70,n:2},
 {id:"tv",name:"TV",sub:"100 W",w:100,n:1},
 {id:"fridge",name:"Fridge",sub:"150 W",w:150,n:1},
 {id:"freezer",name:"Deep freezer",sub:"200 W",w:200,n:0},
 {id:"lights",name:"Light bulbs",sub:"10 W each",w:10,n:6},
 {id:"charge",name:"Phones and laptop charging",sub:"60 W",w:60,n:1},
 {id:"pump",name:"Water pump",sub:"750 W",w:750,n:0},
 {id:"ac",name:"Air conditioner (1 HP)",sub:"900 W",w:900,n:0},
 {id:"heavy",name:"Iron, kettle or microwave",sub:"1,500 W",w:1500,n:0}
];
var PLACEMENTS=[
 {id:"far",name:"Outside, far from the house",desc:"6 m or more from any window, door or vent",lv:"ok"},
 {id:"near",name:"Outside, but close to a window or door",desc:"Less than 6 m away",lv:"warn"},
 {id:"covered",name:"Under a porch, in a passage or on a balcony",desc:"Covered or half-open space",lv:"bad"},
 {id:"inside",name:"Inside a room, kitchen, store or garage",desc:"Indoors, even with the door open",lv:"bad"}
];
var state={placement:"far",counts:{}};
APPLIANCES.forEach(function(a){state.counts[a.id]=a.n;});
var $=function(id){return document.getElementById(id);};
var N=new Intl.NumberFormat("en-NG");
function naira(x){return "₦"+N.format(Math.round(x));}
function nairaShort(x){
  if(x>=1e6)return "₦"+(x/1e6).toFixed(x>=1e7?0:2).replace(/\.?0+$/,"")+"m";
  return naira(x);
}
function num(s){return parseFloat(String(s).replace(/[^0-9.]/g,""))||0;}
function fmtInput(el){var v=num(el.value);el.value=v?N.format(v):"";}

// ---- build UI ----
var ul=$("appliances");
APPLIANCES.forEach(function(a){
  var li=document.createElement("li");
  li.innerHTML='<span class="name">'+a.name+'<small>'+a.sub+'</small></span>'+
    '<span class="stepper"><button type="button" aria-label="Fewer '+a.name+'" data-d="-1" data-id="'+a.id+'">−</button>'+
    '<output id="n-'+a.id+'">'+a.n+'</output>'+
    '<button type="button" aria-label="More '+a.name+'" data-d="1" data-id="'+a.id+'">+</button></span>';
  ul.appendChild(li);
});
ul.addEventListener("click",function(e){
  var b=e.target.closest("button");if(!b)return;
  var id=b.dataset.id,d=+b.dataset.d,max=id==="lights"?30:10;
  state.counts[id]=Math.max(0,Math.min(max,state.counts[id]+d));
  $("n-"+id).textContent=state.counts[id];calc();
});
var pl=$("placement");
PLACEMENTS.forEach(function(p){
  var b=document.createElement("button");b.type="button";b.className="choice";b.setAttribute("role","radio");
  b.dataset.id=p.id;b.setAttribute("aria-checked",p.id===state.placement);
  b.innerHTML="<b>"+p.name+"</b><span>"+p.desc+"</span>";pl.appendChild(b);
});
pl.addEventListener("click",function(e){
  var b=e.target.closest(".choice");if(!b)return;state.placement=b.dataset.id;
  [].forEach.call(pl.children,function(c){c.setAttribute("aria-checked",c===b);});calc();
});
["spend","price"].forEach(function(id){
  $(id).addEventListener("input",calc);
  $(id).addEventListener("blur",function(){fmtInput(this);});
});
$("period").addEventListener("change",calc);
$("sleeping").addEventListener("change",calc);

// ---- calculation ----
var R={};
function calc(){
  var spend=num($("spend").value),price=num($("price").value)||1149,per=$("period").value;
  var perMonth=per==="week"?spend*52/12:per==="day"?spend*365/12:spend;
  var litresMonth=perMonth/price,kwhDay=litresMonth*12/365/A.litresPerKwh;
  var peakW=APPLIANCES.reduce(function(s,a){return s+a.w*state.counts[a.id];},0);
  // solar sizing
  var kwp=kwhDay/(A.sunHours*(1-A.losses));
  var panels=Math.max(kwhDay>0?1:0,Math.ceil(kwp*1000/400));
  var panelCost=panels*400*A.panelPerW;
  var battKwh=Math.max(A.batteryMinKwh,kwhDay*A.nightShare/A.batteryUsable);
  var battCost=battKwh*A.batteryPerKwh;
  var kvaNeeded=Math.max(peakW,500)/800,sizes=[1,1.5,2.5,3.5,5,7.5,10,15];
  var kva=sizes.find(function(s){return s>=kvaNeeded;})||sizes[sizes.length-1];
  var invCost=Math.max(A.inverterMin,kva*A.inverterPerKva);
  var equip=panelCost+battCost+invCost;
  var install=Math.max(A.installMin,equip*A.installShare);
  var total=perMonth>0?equip+install:0;
  var monthlySave=perMonth*(1-A.generatorShareKept);
  var payback=monthlySave>0?total/monthlySave:0;
  var save5=monthlySave*60-total;
  R={perMonth:perMonth,year:perMonth*12,five:perMonth*60,litres:litresMonth,
     perKwh:kwhDay>0?perMonth/(kwhDay*365/12):0,kwhDay:kwhDay,
     total:total,panels:panels,kwp:panels*0.4,battKwh:battKwh,kva:kva,
     panelCost:panelCost,battCost:battCost,invCost:invCost,install:install,payback:payback,save5:save5};
  $("r-month").textContent=naira(R.perMonth);
  $("st-month").textContent=naira(R.perMonth);
  $("r-year").textContent=naira(R.year);
  $("r-five").textContent=nairaShort(R.five);
  $("r-litres").textContent=N.format(Math.round(R.litres))+" litres";
  $("r-kwh").textContent=naira(R.perKwh)+" per kWh";
  $("s-cost").textContent=total?nairaShort(total):"₦0";
  $("s-panels").textContent=panels+" × 400 W · "+naira(panelCost);
  $("s-battery").textContent=battKwh.toFixed(1)+" kWh · "+naira(battCost);
  $("s-inverter").textContent=kva+" kVA · "+naira(invCost);
  $("s-install").textContent=naira(install);
  $("s-save5").textContent=total?naira(Math.max(0,R.save5)):"₦0";
  $("s-payback").innerHTML=total?(payback<=60?"It pays for itself in about <b>"+Math.max(1,Math.round(payback))+" months</b>.":"It would take over five years to pay for itself."):"Enter your petrol spend to see this.";
  risk();
}
function risk(){
  var p=PLACEMENTS.filter(function(x){return x.id===state.placement;})[0];
  var sleep=$("sleeping").checked,bad=p.lv==="bad";
  var el=$("risk"),lv=$("risk-level"),tx=$("risk-text"),tips=$("risk-tips");
  var level=p.lv;if(p.lv==="warn"&&sleep)level="bad";
  el.className="card risk lv-"+level;
  var title={far:"Lower risk",near:sleep?"Dangerous":"Risky",covered:"Dangerous",inside:"This can kill"}[p.id];
  lv.textContent=title;
  tx.textContent={
   far:"Distance is the best protection you have. Fumes can still drift in if the wind blows towards the house, so keep the exhaust pointing away.",
   near:"Fumes enter through windows and doors, even ones that look closed. Move the generator at least 6 m away from every opening.",
   covered:"A porch, passage or balcony traps exhaust. The gas builds up and drifts into the rooms. Move it out into the open.",
   inside:"Running a generator indoors fills the room with carbon monoxide within minutes. Do not do this, even for a short time."}[p.id];
  var t=[];
  if(sleep)t.push("Never leave it running while people sleep. Carbon monoxide gives no smell and no warning, and sleeping people do not wake up.");
  if(p.lv!=="ok")t.push("Place it in the open, at least 6 m (20 ft) from windows, doors and vents.");
  t.push("Buy a battery-powered carbon monoxide alarm and put it in the room where people sleep.");
  t.push("Headache, dizziness, nausea or confusion while it runs: get everyone into fresh air and call for help.");
  tips.innerHTML=t.map(function(x){return "<li>"+x+"</li>";}).join("");
  R.riskTitle=title;R.riskLevel=level;
}

// ---- chart from the death list ----
(function(){
  var d=window.FUME_DEATHS;if(!d)return;
  var max=d.by_state[0].deaths,total=d.by_state.reduce(function(s,r){return s+r.deaths;},0);
  $("chart").innerHTML=d.by_state.map(function(r){
    var nd=r.state==="Place not given";
    return '<div class="bar"><span>'+r.state+'</span><i class="'+(nd?"nd":"")+'" style="width:'+(r.deaths/max*100)+'%"></i><b>'+r.deaths+'</b></div>';
  }).join("");
  $("chart-note").textContent=total+" deaths in "+d.incidents+" incidents. This is only what we found in news reports, so it is a minimum.";
})();

// ---- share card ----
function card(){
  var c=document.createElement("canvas");c.width=1080;c.height=1350;var x=c.getContext("2d");
  x.fillStyle="#f4f1ea";x.fillRect(0,0,1080,1350);
  x.fillStyle="#1c1b17";x.font="600 34px system-ui,sans-serif";x.fillText("Generator check",70,110);
  x.fillStyle="#6a665b";x.font="500 44px Georgia,serif";x.fillText("My generator costs me about",70,260);
  x.fillStyle="#1c1b17";x.font="600 150px Georgia,serif";x.fillText(naira(R.perMonth),70,420);
  x.fillStyle="#6a665b";x.font="500 44px system-ui,sans-serif";x.fillText("a month, "+naira(R.year)+" a year",70,490);
  x.fillStyle="#0d5c3b";x.fillRect(70,580,940,6);
  x.fillStyle="#1c1b17";x.font="600 46px Georgia,serif";x.fillText("Solar could replace it for",70,690);
  x.fillStyle="#0d5c3b";x.font="600 120px Georgia,serif";x.fillText(nairaShort(R.total),70,820);
  x.fillStyle="#1c1b17";x.font="500 44px system-ui,sans-serif";
  x.fillText(R.payback&&R.payback<=60?"and pays for itself in about "+Math.max(1,Math.round(R.payback))+" months":"",70,890);
  var bad=R.riskLevel==="bad";
  x.fillStyle=bad?"#fbe7e4":R.riskLevel==="warn"?"#fbefd2":"#e1efe7";x.fillRect(70,970,940,190);
  x.fillStyle=bad?"#b3261e":R.riskLevel==="warn"?"#8a5a00":"#0d5c3b";x.font="600 54px Georgia,serif";
  x.fillText("Generator placement: "+R.riskTitle,100,1060);
  x.fillStyle="#1c1b17";x.font="500 34px system-ui,sans-serif";
  x.fillText(bad?"Fumes can kill. Keep it 6 m outside.":"Keep it 6 m from windows and doors.",100,1115);
  x.fillStyle="#6a665b";x.font="500 30px system-ui,sans-serif";
  x.fillText("Check yours: "+location.host+location.pathname.replace(/index\.html$/,""),70,1270);
  return c;
}
$("share").addEventListener("click",function(){
  var url=location.href.split("#")[0];
  var text="My generator costs me about "+naira(R.perMonth)+" a month. Check yours: "+url;
  card().toBlob(function(b){
    var f=new File([b],"generator-check.png",{type:"image/png"});
    if(navigator.canShare&&navigator.canShare({files:[f]})){
      navigator.share({files:[f],text:text}).catch(function(){});
    }else{
      var a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="generator-check.png";a.click();
      window.open("https://wa.me/?text="+encodeURIComponent(text),"_blank");
    }
  });
});

// ---- lead ----
var dlg=$("lead");
$("quote").addEventListener("click",function(){
  $("lead-note").textContent=window.LEAD_WHATSAPP?"":"Demo mode: no WhatsApp number is connected yet, so nothing is sent.";
  dlg.showModal();
});
$("lead-form").addEventListener("submit",function(e){
  var v=e.submitter&&e.submitter.value;if(v==="cancel")return;
  e.preventDefault();
  if(!window.LEAD_WHATSAPP||!this.reportValidity())return;
  var f=new FormData(this);
  var msg="Solar quote request\nName: "+f.get("name")+"\nPhone: "+f.get("phone")+"\nArea: "+f.get("area")+
   "\nGenerator spend: "+naira(R.perMonth)+" a month\nSystem: "+R.panels+" x 400W panels, "+R.battKwh.toFixed(1)+" kWh battery, "+R.kva+" kVA inverter (est. "+naira(R.total)+")";
  window.open("https://wa.me/"+window.LEAD_WHATSAPP+"?text="+encodeURIComponent(msg),"_blank");
  dlg.close();
});

fmtInput($("spend"));fmtInput($("price"));calc();
})();
(function(){var s=document.getElementById("sticky"),r=document.getElementById("r-top");
 if(!("IntersectionObserver" in window))return;
 new IntersectionObserver(function(e){s.classList.toggle("hide",e[0].isIntersecting);}).observe(r);})();
