/* =========================
   GATE MESAFE HARİTASI
   (gate_distances.csv mantığı)
========================= */
const gateDistances = {
  1: {2:300, 3:600, 4:900, 5:1200, 6:700},
  2: {1:300, 3:350, 4:650, 5:900, 7:400},
  3: {2:350, 4:800, 5:700, 8:450},
  4: {3:800, 5:700, 9:500},
  5: {4:700, 10:600},
  6: {1:700, 7:300, 8:500},
  7: {6:300, 8:350, 9:600},
  8: {7:350, 9:400, 3:450},
  9: {8:400, 10:300, 4:500},
  10:{9:300, 5:600}
};

/* =========================
   YARDIMCI FONKSİYONLAR
========================= */
const el = id => document.getElementById(id);

function showError(msg){
  el("errorBox").classList.remove("d-none");
  el("okBox").classList.add("d-none");
  el("errorBox").innerText = msg;
}

function showOk(msg){
  el("okBox").classList.remove("d-none");
  el("errorBox").classList.add("d-none");
  el("okBox").innerText = msg;
  setTimeout(() => el("okBox").classList.add("d-none"), 1800);
}

function clearMsgs(){
  el("errorBox").classList.add("d-none");
  el("okBox").classList.add("d-none");
}

/* =========================
   GATE MESAFE SATIRI
========================= */
function gateDistanceInfo(gateId){
  const d = gateDistances[gateId];
  if(!d) return "";
  return Object.entries(d)
    .map(([g,m]) => `G${g}: ${m}m`)
    .join(" · ");
}

/* =========================
   GATE KARTI
========================= */
function gateCardHtml(gateId, allowBig, flightsHere){
  const badge = allowBig
    ? `<span class="gate-badge">Big OK</span>`
    : `<span class="gate-badge restrict">Big YOK</span>`;

  const pills = flightsHere.length
    ? flightsHere.map(f => `
        <span class="flight-pill ${f.aircraft_type}">
          <span class="dot"></span>
          ${f.flight_id}
          ${f.locked ? "🔒" : ""}
        </span>
      `).join("")
    : `<div class="text-muted small">Boş</div>`;

  return `
    <div class="gate-card">
      <div class="gate-head">
        <div class="gate-id">Gate ${gateId}</div>
        ${badge}
      </div>

      <div class="gate-flights">${pills}</div>

      <div class="gate-distance">
        ${gateDistanceInfo(gateId)}
      </div>
    </div>
  `;
}

/* =========================
   UÇUŞ TABLO SATIRI
========================= */
function flightRowHtml(f){
  return `
    <tr>
      <td class="fw-semibold">${f.flight_id} ${f.locked ? "🔒" : ""}</td>
      <td class="text-muted">${f.arrival}–${f.departure}</td>
      <td>
        <span class="badge ${f.aircraft_type==="big" ? "text-bg-danger":"text-bg-success"}">
          ${f.aircraft_type}
        </span>
      </td>
      <td>${f.preferred_gate}</td>
      <td class="fw-semibold">${f.assigned_gate}</td>
      <td class="text-muted">${Math.round(f.walk_meters)}</td>
    </tr>
  `;
}

/* =========================
   TÜM EKRANI RENDER ET
========================= */
function renderAll(result){
  const flights = result?.flights || [];
  el("flightCount").innerText = `${flights.length} uçuş`;
  el("badgeObjective").innerText =
    result?.status==="ok" ? `Toplam maliyet: ${Math.round(result.objective)}` : "Toplam maliyet: -";

  // TABLO
  el("flightsTbody").innerHTML = flights.length
    ? flights.map(flightRowHtml).join("")
    : `<tr><td colspan="6" class="text-muted p-3">Henüz uçuş yok.</td></tr>`;

  // GATE BOARD
  const bigAllowed = {1:0,2:1,3:0,4:0,5:1,6:1,7:0,8:1,9:0,10:0};
  const byGate = {};
  for(let g=1; g<=10; g++) byGate[g]=[];
  flights.forEach(f => byGate[f.assigned_gate]?.push(f));

  el("leftGates").innerHTML =
    [1,2,3,4,5].map(g => gateCardHtml(g, bigAllowed[g]===1, byGate[g])).join("");

  el("rightGates").innerHTML =
    [6,7,8,9,10].map(g => gateCardHtml(g, bigAllowed[g]===1, byGate[g])).join("");
}

/* =========================
   API ÇAĞRILARI
========================= */
async function addFlightAndOptimize(){
  clearMsgs();
  const payload = {
    flight_id: el("flight_id").value,
    arrival: el("arrival").value,
    departure: el("departure").value,
    preferred_gate: parseInt(el("preferred_gate").value,10),
    aircraft_type: el("aircraft_type").value,
    passengers: parseInt(el("passengers").value,10)
  };

  const res = await fetch("/api/flights",{
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(payload)
  });
  const data = await res.json();
  if(!res.ok){
    showError(data.message || "Uçuş eklenemedi");
    return;
  }
  renderAll(data);
  showOk("Uçuş eklendi ve optimize edildi");
}

async function optimize(){
  clearMsgs();
  const res = await fetch("/api/optimize",{method:"POST"});
  const data = await res.json();
  if(!res.ok){
    showError(data.message || "Optimizasyon hatası");
    return;
  }
  renderAll(data);
  showOk("Optimizasyon güncellendi");
}

async function resetAll(){
  clearMsgs();
  await fetch("/api/reset",{method:"POST"});
  renderAll({status:"ok",objective:0,flights:[]});
  showOk("Sıfırlandı");
}

window.addEventListener("DOMContentLoaded",()=>{
  el("btnAdd").onclick = addFlightAndOptimize;
  el("btnOptimize").onclick = optimize;
  el("btnReset").onclick = resetAll;
  optimize();
});
