/* ==========================================================
   LoadIQ - Presentation tier JavaScript
   1. Client-side form validation (same rules as validation.py)
   2. Live profit estimate and target rate while typing
   3. Diesel price for the chosen region -> our Flask route (never EIA directly)
   4. Compare checkbox counter
   5. Delete confirmation
   ========================================================== */

// Same pattern as NUMBER_PATTERN in validation.py:
// optional minus, digits, optional decimals. "1e3", "abc", "Infinity" fail.
const NUMBER_PATTERN = /^-?(\d+(\.\d*)?|\.\d+)$/;

// Format a number as dollars, e.g. 1234.5 -> "$1,234.50"
function formatMoney(value) {
  const sign = value < 0 ? "-" : "";
  return sign + "$" + Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

// Round like the server does, e.g. roundTo(12.345, 2) -> 12.35
function roundTo(value, places) {
  const factor = Math.pow(10, places);
  return Math.round(value * factor) / factor;
}

// Same as clean_number_text() in validation.py: " $1,050 " -> "1050"
function cleanNumberText(text) {
  return text.trim().replace(/[$,]/g, "");
}

/* ---------- 1. Client-side validation ---------- */

// Return an error message for one input, or "" if it is valid.
// This mirrors check_number() and the text checks in validation.py.
// The rules themselves come from data-* attributes written by the template.
function checkField(input) {
  const label = input.dataset.label;

  if (!input.dataset.number) {
    const text = input.value.trim();
    if (text === "") return label + " is required.";
    if (text.length > Number(input.dataset.maxLength)) {
      return label + " must be " + input.dataset.maxLength + " characters or less.";
    }
    return "";
  }

  const raw = cleanNumberText(input.value);
  const min = Number(input.dataset.min);
  const max = Number(input.dataset.max);

  if (raw === "") return input.dataset.required ? label + " is required." : "";
  if (!NUMBER_PATTERN.test(raw)) return label + " must be a number.";

  const number = Number(raw);
  if (input.dataset.minExclusive && number <= min) {
    return label + " must be greater than " + min.toLocaleString("en-US") + ".";
  }
  if (number < min || number > max) {
    return label + " must be between " + min.toLocaleString("en-US") +
           " and " + max.toLocaleString("en-US") + ".";
  }
  return "";
}

// Check one input and show or clear its error message.
function validateField(input) {
  const message = checkField(input);
  const field = input.closest(".field");
  field.querySelector(".field-error").textContent = message;
  field.classList.toggle("has-error", message !== "");
  return message === "";
}

// Read a valid number input. Blank optional fields count as 0.
function readNumber(id) {
  const raw = cleanNumberText(document.getElementById(id).value);
  return raw === "" ? 0 : Number(raw);
}

/* ---------- 2. Live estimate (same formulas as calculator.py) ---------- */
const ESTIMATE_IDS = ["est-miles", "est-fuel", "est-driver", "est-truck", "est-other",
  "est-expenses", "est-profit", "est-margin", "est-ppm",
  "est-breakeven", "est-target", "est-target-mile", "est-gap"];

function setText(id, text) {
  document.getElementById(id).textContent = text;
}

function updateEstimate() {
  const form = document.getElementById("load-form");
  const badge = document.getElementById("est-badge");
  const numberInputs = form.querySelectorAll("input[data-number]");

  // Only estimate when every number passes the same checks the server uses.
  const allValid = Array.from(numberInputs).every(function (input) {
    return checkField(input) === "";
  });

  if (!allValid) {
    ESTIMATE_IDS.forEach(function (id) { setText(id, "–"); });
    setText("est-gap-label", "Rate gap");
    document.getElementById("est-bar").innerHTML = "";
    badge.textContent = "Incomplete";
    badge.className = "badge badge-neutral";
    return;
  }

  const revenue = readNumber("revenue");
  const loadedMiles = readNumber("loaded_miles");
  const totalMiles = loadedMiles + readNumber("empty_miles");
  const fuelCost = (totalMiles / readNumber("mpg")) * readNumber("fuel_price");
  const driverCost = totalMiles * readNumber("driver_pay_rate");
  const truckCost = totalMiles * readNumber("overhead_per_mile");
  const tolls = readNumber("tolls");
  const other = readNumber("other_expenses");

  // Round exactly like calculator.py so the badge matches the server.
  const expenses = roundTo(fuelCost + driverCost + truckCost + tolls + other, 2);
  const profit = roundTo(revenue - expenses, 2);
  const margin = roundTo((profit / revenue) * 100, 1);
  const targetMargin = Number(form.dataset.targetMargin);

  setText("est-miles", totalMiles.toLocaleString("en-US"));
  setText("est-fuel", formatMoney(fuelCost));
  setText("est-driver", formatMoney(driverCost));
  setText("est-truck", formatMoney(truckCost));
  setText("est-other", formatMoney(tolls + other));
  setText("est-expenses", formatMoney(expenses));
  setText("est-profit", formatMoney(profit));
  setText("est-margin", margin.toFixed(1) + "%");
  setText("est-ppm", formatMoney(profit / totalMiles));

  // Same decision rules as get_decision() in calculator.py.
  if (profit < 0) {
    badge.textContent = "Unprofitable";
    badge.className = "badge badge-bad";
  } else if (margin >= targetMargin) {
    badge.textContent = "Profitable";
    badge.className = "badge badge-good";
  } else {
    badge.textContent = "Low Margin";
    badge.className = "badge badge-warn";
  }

  // Target rate: the revenue needed to keep the target margin as profit.
  // Rounded UP to the next cent, same as target_rate() in calculator.py.
  const targetCents = (expenses / (1 - targetMargin / 100)) * 100;
  const target = Math.ceil(roundTo(targetCents, 6)) / 100;
  const gap = roundTo(target - revenue, 2);
  setText("est-breakeven", formatMoney(expenses));
  setText("est-target", formatMoney(target));
  setText("est-target-mile", formatMoney(target / loadedMiles));
  if (gap > 0) {
    setText("est-gap-label", "Raise rate by");
    setText("est-gap", formatMoney(gap));
  } else {
    setText("est-gap-label", "Above target by");
    setText("est-gap", formatMoney(-gap));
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

/* ---------- 3. Diesel price for the chosen region ---------- */

// Every price request gets a number. Only the newest request may update the
// form, so a slow answer for an old region can never overwrite a newer one.
let latestPriceRequest = 0;

function setPriceLoading(isLoading) {
  const button = document.getElementById("fetch-diesel");
  button.disabled = isLoading;
  button.textContent = isLoading ? "Loading..." : "Get Current EIA Price";
  // Block saving while a price is loading so region and price can't mismatch.
  document.getElementById("save-btn").disabled = isLoading;
}

async function fetchDieselPrice() {
  const select = document.getElementById("fuel_region");
  const region = select.value;
  const regionName = select.options[select.selectedIndex].text;
  const sourceText = document.getElementById("fuel-source-text");

  latestPriceRequest += 1;
  const requestNumber = latestPriceRequest;

  setPriceLoading(true);
  sourceText.textContent = "Loading " + regionName + " price...";
  try {
    // Calls OUR Flask server. Flask calls the EIA API with the secret key.
    const response = await fetch("/api/diesel-price?region=" + encodeURIComponent(region));
    if (!response.ok) throw new Error("Server returned " + response.status);
    const data = await response.json();

    if (requestNumber !== latestPriceRequest) return; // a newer request replaced this one

    const priceInput = document.getElementById("fuel_price");
    priceInput.value = data.price.toFixed(3);
    sourceText.textContent = "Source: " + data.label;
    validateField(priceInput);
    updateEstimate();
  } catch (error) {
    if (requestNumber !== latestPriceRequest) return;
    sourceText.textContent = "Could not load the " + regionName +
      " price. Enter it manually (it will be saved as a manual entry).";
  } finally {
    if (requestNumber === latestPriceRequest) setPriceLoading(false);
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

  // Typing a price by hand: cancel any pending EIA request and mark it manual.
  // (The server also re-checks the source when the load is saved.)
  document.getElementById("fuel_price").addEventListener("input", function () {
    latestPriceRequest += 1;
    setPriceLoading(false);
    document.getElementById("fuel-source-text").textContent = "Source: Manual entry";
  });

  // Choosing a region loads that region's price right away.
  document.getElementById("fuel_region").addEventListener("change", fetchDieselPrice);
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
