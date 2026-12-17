"""
Графічний (веб) інтерфейс до БД «Мікропроцесори».
Запуск: python web.py  ->  відкрити у браузері http://localhost:5000
Використовує ті самі функції запитів, що й консольний застосунок main.py.
"""
import datetime
import decimal

from flask import Flask, jsonify, request, Response
from werkzeug.exceptions import HTTPException

import psycopg2

import main as db

app = Flask(__name__)


def to_json(obj):
    if isinstance(obj, decimal.Decimal):
        return float(obj)
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.strftime("%d.%m.%Y")
    raise TypeError(type(obj))


app.json.default = to_json
app.json.ensure_ascii = False


def num(name, cast):
    raw = request.args.get(name, "").strip()
    if not raw:
        return None
    try:
        return cast(raw)
    except ValueError:
        return None


@app.errorhandler(Exception)
def on_error(e):
    if isinstance(e, HTTPException):
        return e
    if isinstance(e, psycopg2.OperationalError):
        msg = ("Не вдалося підключитися до БД. Перевірте, що Docker контейнер запущений. "
               "Деталі: " + str(e).strip().splitlines()[0])
        print("ПОМИЛКА ПІДКЛЮЧЕННЯ ДО БД:", str(e).strip())
    else:
        msg = f"Помилка роботи з БД: {e}"
    return jsonify(error=msg), 500


@app.get("/api/options")
def options():
    return jsonify(
        makers=[r["name"] for r in db.run_query("SELECT name FROM manufacturers ORDER BY name")],
        sockets=[r["name"] for r in db.run_query("SELECT name FROM sockets ORDER BY name")],
        memory=[r["memory_type"] for r in db.run_query(
            "SELECT DISTINCT memory_type FROM processors ORDER BY 1")],
    )


@app.get("/api/search")
def search():
    igpu = request.args.get("igpu", "")
    rows = db.search_processors(
        maker=request.args.get("maker") or None,
        socket=request.args.get("socket") or None,
        min_cores=num("min_cores", int), min_threads=num("min_threads", int),
        max_tdp=num("max_tdp", int), min_boost=num("min_boost", float),
        min_l3=num("min_l3", int), min_price=num("min_price", float),
        max_price=num("max_price", float),
        has_igpu={"yes": True, "no": False}.get(igpu),
        year_from=num("year_from", int), year_to=num("year_to", int),
        memory_type=request.args.get("memory") or None,
        name_like=request.args.get("name") or None,
        order_by=request.args.get("order_by", "model"),
        descending=request.args.get("desc") == "1",
    )
    return jsonify(rows)


ANALYTICS = {
    "top_boost": ("Топ 5 за boost частотою", lambda: db.top_by_boost(5)),
    "efficiency": ("Топ 5 за енергоефективністю (потоків на Вт)", lambda: db.most_efficient(5)),
    "price_core": ("Ціна за одне ядро", lambda: db.price_per_core(20)),
    "by_maker": ("Статистика за виробниками", db.stats_by_maker),
    "by_socket": ("Кількість моделей за сокетами", db.count_by_socket),
    "hybrid": ("Гібридні процесори (P+E ядра)", db.hybrid_processors),
    "sources": ("Перелік усіх джерел", db.all_sources),
}


@app.get("/api/analytics/<name>")
def analytics(name):
    if name not in ANALYTICS:
        return jsonify(error="Невідомий запит"), 404
    title, fn = ANALYTICS[name]
    return jsonify(title=title, rows=fn())


@app.get("/api/analytics")
def analytics_list():
    return jsonify([{"id": k, "title": v[0]} for k, v in ANALYTICS.items()])


@app.get("/api/sources")
def sources():
    return jsonify(db.sources_for_processor(request.args.get("model", "")))


@app.get("/")
def index():
    return Response(PAGE, mimetype="text/html")


PAGE = r"""<!DOCTYPE html>
<html lang="uk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Мікропроцесори: база даних</title>
<style>
:root{--bg:#f4f6fa;--card:#fff;--ink:#1d2433;--mut:#667085;--acc:#2457d6;--line:#e3e7ef;--ok:#157f4b}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 "Segoe UI",system-ui,Arial,sans-serif;background:var(--bg);color:var(--ink)}
header{background:#14213d;color:#fff;padding:16px 28px;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;font-size:20px;font-weight:600}header span{opacity:.75;font-size:13px}
nav{display:flex;gap:4px;padding:0 24px;background:#fff;border-bottom:1px solid var(--line)}
nav button{border:0;background:none;padding:13px 18px;font:inherit;color:var(--mut);cursor:pointer;border-bottom:3px solid transparent}
nav button.on{color:var(--acc);border-color:var(--acc);font-weight:600}
main{padding:22px 24px;max-width:1400px;margin:0 auto}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px 14px}
label{display:block;font-size:12px;color:var(--mut);margin-bottom:3px}
input,select{width:100%;padding:8px 10px;border:1px solid #cfd6e4;border-radius:8px;font:inherit;background:#fff}
input:focus,select:focus{outline:2px solid #b9cbf7;border-color:var(--acc)}
.actions{display:flex;gap:10px;margin-top:16px;align-items:center;flex-wrap:wrap}
button.btn{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 20px;font:inherit;cursor:pointer}
button.btn.sec{background:#e8edf8;color:#223}button.btn:hover{filter:brightness(1.07)}
.count{color:var(--mut);margin-left:auto}
.tw{overflow:auto;border:1px solid var(--line);border-radius:10px;max-height:62vh}
table{border-collapse:collapse;width:100%;font-size:14px}
th{position:sticky;top:0;background:#eef2fa;text-align:left;padding:9px 12px;white-space:nowrap;font-weight:600;border-bottom:1px solid var(--line)}
th.s{cursor:pointer}th.s:hover{color:var(--acc)}
td{padding:8px 12px;border-bottom:1px solid #eef0f5;white-space:nowrap}
tbody tr:hover{background:#f5f8ff}tbody tr.clk{cursor:pointer}
.tag{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:600}
.Intel{background:#e0ecff;color:#1d4ed8}.AMD{background:#ffe4e1;color:#b42318}
.yes{color:var(--ok);font-weight:600}
.pills{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px}
.pill{border:1px solid #cfd6e4;background:#fff;border-radius:99px;padding:7px 15px;cursor:pointer;font:inherit}
.pill.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.bar{display:flex;align-items:center;gap:8px}.bar i{display:block;height:10px;border-radius:5px;background:#7aa2f7}
.empty{padding:30px;text-align:center;color:var(--mut)}
.err{background:#fee4e2;color:#912018;border-radius:8px;padding:10px 14px;margin-bottom:14px}
#panel{position:fixed;right:0;top:0;bottom:0;width:430px;max-width:96vw;background:#fff;box-shadow:-8px 0 30px #0003;transform:translateX(105%);transition:.2s;padding:22px;overflow:auto;z-index:5}
#panel.open{transform:none}#panel h3{margin:0 0 4px}#panel .x{float:right;cursor:pointer;font-size:22px;color:var(--mut)}
#panel a{color:var(--acc);word-break:break-all}#panel li{margin-bottom:10px}
a{color:var(--acc)}
</style></head><body>
<header><h1>Мікропроцесори: моделі та базові характеристики</h1><span>PostgreSQL · Docker · Python</span></header>
<nav id="nav"><button class="on" data-t="s">Пошук і фільтр</button><button data-t="a">Аналітика</button></nav>
<main>
<section id="tab-s">
 <div class="card">
  <div class="grid">
   <div><label>Виробник</label><select id="maker"><option value="">Усі</option></select></div>
   <div><label>Сокет</label><select id="socket"><option value="">Усі</option></select></div>
   <div><label>Тип пам'яті</label><select id="memory"><option value="">Будь-який</option></select></div>
   <div><label>Вбудована графіка</label><select id="igpu"><option value="">Не важливо</option><option value="yes">Є</option><option value="no">Немає</option></select></div>
   <div><label>Частина назви моделі</label><input id="name" placeholder="напр. X3D"></div>
   <div><label>Мін. ядер</label><input id="min_cores" type="number" min="1"></div>
   <div><label>Мін. потоків</label><input id="min_threads" type="number" min="1"></div>
   <div><label>Макс. TDP, Вт</label><input id="max_tdp" type="number" min="1"></div>
   <div><label>Мін. boost, ГГц</label><input id="min_boost" type="number" step="0.1" min="0"></div>
   <div><label>Мін. L3 кеш, МБ</label><input id="min_l3" type="number" min="1"></div>
   <div><label>Ціна від, $</label><input id="min_price" type="number" min="0"></div>
   <div><label>Ціна до, $</label><input id="max_price" type="number" min="0"></div>
   <div><label>Рік виходу від</label><input id="year_from" type="number" min="2000"></div>
   <div><label>Рік виходу до</label><input id="year_to" type="number" min="2000"></div>
  </div>
  <div class="actions"><button class="btn" id="go">Знайти</button><button class="btn sec" id="reset">Скинути фільтри</button><span class="count" id="count"></span></div>
 </div>
 <div id="err"></div>
 <div class="tw" id="res"></div>
 <p style="color:var(--mut);font-size:13px">Натисніть на заголовок стовпця, щоб відсортувати. Натисніть на рядок, щоб побачити джерела інформації про процесор.</p>
</section>
<section id="tab-a" hidden>
 <div class="pills" id="pills"></div>
 <h3 id="atitle" style="margin:6px 0 10px"></h3>
 <div class="tw" id="ares"></div>
</section>
</main>
<aside id="panel"><span class="x" id="px">×</span><h3 id="pt"></h3><p style="color:var(--mut);margin-top:0">Джерела інформації</p><ul id="pl" style="padding-left:18px"></ul></aside>
<script>
const $=id=>document.getElementById(id);
const COLS=[["maker","Виробник"],["model","Модель",1,"model"],["socket","Сокет"],["arch","Архітектура"],["cores","Ядра",1,"cores"],["threads","Потоки",1,"threads"],["base_ghz","База, ГГц",1,"base"],["boost_ghz","Boost, ГГц",1,"boost"],["l3_mb","L3, МБ",1,"l3"],["tdp_w","TDP, Вт",1,"tdp"],["igpu","iGPU"],["released","Вихід",1,"date"],["price_usd","Ціна, $",1,"price"]];
let order="model",desc=false;
const FIELDS=["maker","socket","memory","igpu","name","min_cores","min_threads","max_tdp","min_boost","min_l3","min_price","max_price","year_from","year_to"];
async function api(u){const r=await fetch(u);const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
function esc(s){return String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
function cell(k,v){
 if(k==="maker")return `<span class="tag ${esc(v)}">${esc(v)}</span>`;
 if(k==="igpu")return v?'<span class="yes">так</span>':"ні";
 if(typeof v==="string"&&/^https?:/.test(v))return `<a href="${esc(v)}" target="_blank" rel="noopener">${esc(v)}</a>`;
 return esc(v)}
async function search(){
 $("err").innerHTML="";
 const q=new URLSearchParams();FIELDS.forEach(f=>{if($(f).value)q.set(f,$(f).value)});
 q.set("order_by",order);if(desc)q.set("desc","1");
 try{
  const rows=await api("/api/search?"+q);
  $("count").textContent="Знайдено: "+rows.length;
  if(!rows.length){$("res").innerHTML='<div class="empty">Нічого не знайдено. Спробуйте послабити умови.</div>';return}
  let h="<table><thead><tr>"+COLS.map(c=>`<th ${c[2]?`class="s" data-o="${c[3]}"`:""}>${c[1]}${c[3]===order?(desc?" ▼":" ▲"):""}</th>`).join("")+"</tr></thead><tbody>";
  rows.forEach(r=>{h+=`<tr class="clk" data-m="${esc(r.model)}">`+COLS.map(c=>`<td>${cell(c[0],r[c[0]])}</td>`).join("")+"</tr>"});
  $("res").innerHTML=h+"</tbody></table>";
 }catch(e){$("err").innerHTML=`<div class="err">${esc(e.message)}</div>`}
}
$("res").addEventListener("click",e=>{
 const th=e.target.closest("th.s");if(th){const o=th.dataset.o;desc=(o===order)?!desc:false;order=o;search();return}
 const tr=e.target.closest("tr.clk");if(tr)showSources(tr.dataset.m)});
async function showSources(m){
 $("pt").textContent=m;$("pl").innerHTML="<li>Завантаження…</li>";$("panel").classList.add("open");
 try{const rows=await api("/api/sources?model="+encodeURIComponent(m));
  $("pl").innerHTML=rows.length?rows.map(r=>`<li><b>${esc(r.source)}</b><br><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.url)}</a></li>`).join(""):"<li>Джерел не знайдено</li>"}
 catch(e){$("pl").innerHTML=`<li>${esc(e.message)}</li>`}}
$("px").onclick=()=>$("panel").classList.remove("open");
$("go").onclick=search;
$("reset").onclick=()=>{FIELDS.forEach(f=>$(f).value="");order="model";desc=false;search()};
document.querySelectorAll("#tab-s input").forEach(i=>i.addEventListener("keydown",e=>{if(e.key==="Enter")search()}));
document.querySelectorAll("#tab-s select").forEach(i=>i.addEventListener("change",search));
$("nav").onclick=e=>{const b=e.target.closest("button");if(!b)return;
 document.querySelectorAll("#nav button").forEach(x=>x.classList.toggle("on",x===b));
 $("tab-s").hidden=b.dataset.t!=="s";$("tab-a").hidden=b.dataset.t!=="a"};
const HEAD={maker:"Виробник",model:"Модель",threads:"Потоки",tdp_w:"TDP, Вт",threads_per_watt:"Потоків на Вт",cores:"Ядра",price_usd:"Ціна, $",usd_per_core:"$ за ядро",models:"Моделей",avg_cores:"Сер. ядер",avg_boost_ghz:"Сер. boost, ГГц",avg_tdp_w:"Сер. TDP, Вт",avg_price_usd:"Сер. ціна, $",max_l3_mb:"Макс. L3, МБ",socket:"Сокет",id:"№",name:"Ресурс",processors_linked:"Процесорів",url:"Посилання",arch:"Архітектура",base_ghz:"База, ГГц",boost_ghz:"Boost, ГГц",l3_mb:"L3, МБ",igpu:"iGPU",released:"Вихід"};
async function runA(id,btn){
 document.querySelectorAll(".pill").forEach(x=>x.classList.toggle("on",x===btn));
 try{const j=await api("/api/analytics/"+id);$("atitle").textContent=j.title;
  const rows=j.rows;if(!rows.length){$("ares").innerHTML='<div class="empty">Немає даних</div>';return}
  const keys=Object.keys(rows[0]);
  const barKey=id==="by_socket"?"models":id==="efficiency"?"threads_per_watt":id==="price_core"?"usd_per_core":null;
  const mx=barKey?Math.max(...rows.map(r=>+r[barKey])):0;
  let h="<table><thead><tr>"+keys.map(k=>`<th>${HEAD[k]||k}</th>`).join("")+"</tr></thead><tbody>";
  rows.forEach(r=>{h+="<tr>"+keys.map(k=>k===barKey?`<td><div class="bar"><i style="width:${Math.max(4,120*r[k]/mx)}px"></i>${r[k]}</div></td>`:`<td>${cell(k,r[k])}</td>`).join("")+"</tr>"});
  $("ares").innerHTML=h+"</tbody></table>"}
 catch(e){$("ares").innerHTML=`<div class="err">${esc(e.message)}</div>`}}
(async()=>{
 try{const o=await api("/api/options");
  o.makers.forEach(v=>$("maker").add(new Option(v,v)));o.sockets.forEach(v=>$("socket").add(new Option(v,v)));o.memory.forEach(v=>$("memory").add(new Option(v,v)));
  const l=await api("/api/analytics");$("pills").innerHTML="";
  l.forEach((a,i)=>{const b=document.createElement("button");b.className="pill";b.textContent=a.title;b.onclick=()=>runA(a.id,b);$("pills").appendChild(b);if(i===0)runA(a.id,b)});
 }catch(e){$("err").innerHTML=`<div class="err">${esc(e.message)}</div>`}
 search()})();
</script></body></html>
"""

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)