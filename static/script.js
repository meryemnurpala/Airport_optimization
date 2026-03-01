function addFlight() {
  fetch("/add_flight", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      flight_id: document.getElementById("flight_id").value,
      arrival: document.getElementById("arrival").value,
      departure: document.getElementById("departure").value,
      preferred_gate: parseInt(document.getElementById("preferred_gate").value),
      aircraft_type: document.getElementById("aircraft_type").value,
      passengers: parseInt(document.getElementById("passengers").value)
    })
  }).then(() => alert("Uçuş eklendi"));
}

function optimize() {
  fetch("/optimize", {method: "POST"})
    .then(res => res.json())
    .then(data => {
      document.getElementById("output").innerText =
        JSON.stringify(data, null, 2);
    });
}
