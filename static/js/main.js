/* ==========================================================
   LoadIQ - Presentation tier JavaScript
   1. Client-side form validation (server validates again)
   2. Live profit estimate while typing
   3. "Get Current EIA Price" button -> our Flask route (never EIA directly)
   4. Compare checkbox counter
   5. Delete confirmation
   ========================================================== */

// Format a number as dollars, e.g. 1234.5 -> "$1,234.50"
function formatMoney(value) {
  const sign = value < 0 ? "-" : "";
  return sign + "$" + Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

// Read a number from an input. Blank optional fields count as 0.
// Returns NaN if the text is not a number.
function readNumber(id) {
  const text = document.getElementById(id).value.replace(/[$,]/g, "").trim();
  if (text === "") return 0;
  return Number(text);
}

/* ---------- 1. Client-side validation ---------- */
function validateField(input) {
  const label = input.dataset.label;
  const raw = input.value.replace(/[$,]/g, "").trim();
  let message = "";

  if (input.dataset.required && raw === "") {
    message = label + " is required.";
  } else if (input.dataset.number && raw !== "") {
    const number = Number(raw);
    const min = Number(input.dataset.min);
    const max = Number(input.dataset.max);
    if (Number.isNaN(number)) {
      message = label + " must be a number.";
    } else if ((input.id === "revenue" || input.id === "loaded_miles") && number <= 0) {
      message = label + " must be greater than 0.";
    } else if (number < min || number > max) {
      message = label + " must be between " + min.toLocaleString() + " and " + max.toLocaleString() + ".";
    }
  } else if (input.dataset.max && raw.length > Number(input.dataset.max)) {
    message = label + " must be " + input.dataset.max + " characters or less.";
  }

  const field = input.closest(".field");
  field.querySelector(".field-error").textContent = message;
  field.classList.toggle("has-error", message !== "");
  return message === "";
}

/* ---------- 2. Live estimate (same formulas as calculator.py) ---------- */
function updateEstimate() {
  const revenue = readNumber("revenue");
  const totalMiles = readNumber("loaded_miles") + readNumber("empty_miles");
  const mpg = readNumber("mpg");
  const fuelPrice = readNumber("fuel_price");
  const payRate = readNumber("driver_pay_rate");
  const overheadRate = readNumber("overhead_per_mile");
  const tolls = readNumber("tolls");
  const other = readNumber("other_expenses");

  const values = [revenue, totalMiles, mpg, fuelPrice, payRate, overheadRate, tolls, other];
  const badge = document.getElementById("est-badge");
  const ready = values.every(Number.isFinite) && revenue > 0 && totalMiles > 0 && mpg > 0;

  if (!ready) {
    ["est-miles", "est-fuel", "est-driver", "est-truck", "est-other", "est-expenses",
     "est-profit", "est-margin", "est-ppm"].forEach(function (id) {
      document.getElementById(id).textContent = "–";
    });
    document.getElementById("est-bar").innerHTML = "";
    badge.textContent = "Incomplete";
    badge.className = "badge badge-neutral";
    return;
  }

  const fuelCost = (totalMiles / mpg) * fuelPrice;
  const driverCost = totalMiles * payRate;
  const truckCost = totalMiles * overheadRate;
  const expenses = fuelCost + driverCost + truckCost + tolls + other;
  const profit = revenue - expenses;
  const margin = (profit / revenue) * 100;

  document.getElementById("est-miles").textContent = totalMiles.toLocaleString();
  document.getElementById("est-fuel").textContent = formatMoney(fuelCost);
  document.getElementById("est-driver").textContent = formatMoney(driverCost);
  document.getElementById("est-truck").textContent = formatMoney(truckCost);
  document.getElementById("est-other").textContent = formatMoney(tolls + other);
  document.getElementById("est-expenses").textContent = formatMoney(expenses);
  document.getElementById("est-profit").textContent = formatMoney(profit);
  document.getElementById("est-margin").textContent = margin.toFixed(1) + "%";
  document.getElementById("est-ppm").textContent = formatMoney(profit / totalMiles);

  // Status uses the same 10% target as the server.
  if (margin >= 10) {
    badge.textContent = "Profitable";
    badge.className = "badge badge-good";
  } else if (margin >= 0) {
    badge.textContent = "Low Margin";
    badge.className = "badge badge-warn";
  } else {
    badge.textContent = "Unprofitable";
    badge.className = "badge badge-bad";
  }

  // Expense breakdown bar: each piece's width = its share of total expenses.
  const parts = { fuel: fuelCost, driver: driverCost, truck: truckCost, tolls: tolls, other: other };
  const bar = document.getElementById("est-bar");
  bar.innerHTML = "";
  for (const key in parts) {
    if (parts[key] > 0 && expenses > 0) {
      const seg = document.createElement("span");
      seg.className = "seg seg-" + key;
      seg.style.width = (parts[key] / expenses) * 100 + "%";
      bar.appendChild(seg);
    }
  }
}

/* ---------- 3. Diesel price button ---------- */
async function fetchDieselPrice() {
  const button = document.getElementById("fetch-diesel");
  const region = document.getElementById("fuel_region").value;
  const sourceText = document.getElementById("fuel-source-text");

  button.disabled = true;
  button.textContent = "Loading...";
  try {
    // Calls OUR Flask server. Flask calls the EIA API with the secret key.
    const response = await fetch("/api/diesel-price?region=" + encodeURIComponent(region));
    if (!response.ok) throw new Error("Server returned " + response.status);
    const data = await response.json();

    const priceInput = document.getElementById("fuel_price");
    priceInput.value = data.price.toFixed(3);
    document.getElementById("fuel_price_source").value = data.label;
    sourceText.textContent = "Source: " + data.label;
    validateField(priceInput);
    updateEstimate();
  } catch (error) {
    sourceText.textContent = "Could not load the price. Enter it manually.";
  } finally {
    button.disabled = false;
    button.textContent = "Get Current EIA Price";
  }
}

function initLoadForm() {
  const form = document.getElementById("load-form");
  if (!form) return;

  const inputs = form.querySelectorAll("input[data-label]");
  inputs.forEach(function (input) {
    input.addEventListener("input", updateEstimate);
    input.addEventListener("blur", function () { validateField(input); });
  });

  // If the user types their own price, the source is no longer EIA.
  document.getElementById("fuel_price").addEventListener("input", function () {
    document.getElementById("fuel_price_source").value = "Manual entry";
    document.getElementById("fuel-source-text").textContent = "Source: Manual entry";
  });

  document.getElementById("fetch-diesel").addEventListener("click", fetchDieselPrice);

  // Check every field before sending. If anything is wrong, stop the submit.
  form.addEventListener("submit", function (event) {
    let allValid = true;
    inputs.forEach(function (input) {
      if (!validateField(input)) allValid = false;
    });
    if (!allValid) {
      event.preventDefault();
      const firstError = form.querySelector(".has-error input");
      if (firstError) firstError.focus();
    }
  });

  updateEstimate();
}

/* ---------- 4. Compare selection ---------- */
function initCompare() {
  const form = document.getElementById("compare-form");
  if (!form) return;

  const button = document.getElementById("compare-btn");
  const label = document.getElementById("compare-count");

  form.addEventListener("change", function () {
    const count = form.querySelectorAll("input[name='ids']:checked").length;
    button.disabled = count < 2 || count > 4;
    label.textContent = count === 0 ? "Select 2–4 loads to compare"
      : count + " selected" + (count > 4 ? " (maximum 4)" : "");
  });
}

/* ---------- 5. Confirm before deleting ---------- */
function initConfirmForms() {
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
}

document.addEventListener("DOMContentLoaded", function () {
  initLoadForm();
  initCompare();
  initConfirmForms();
});
