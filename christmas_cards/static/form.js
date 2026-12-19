const omittedCountries = new Set(["us", "usa", "u.s.", "u.s.a.", "united states", "united states of america"]);

function fieldValue(id) {
  const element = document.getElementById(id);
  return element ? element.value.trim() : "";
}

function refreshPreview() {
  const preview = document.getElementById("label-preview-text");
  if (!preview) return;
  const name = fieldValue("name");
  const line1 = fieldValue("line1");
  const line2 = fieldValue("line2");
  const city = fieldValue("city");
  const region = fieldValue("region");
  const postal = fieldValue("postal_code");
  const country = fieldValue("country");
  const lines = [];
  if (name) lines.push(name);
  if (line1) lines.push(line1);
  if (line2) lines.push(line2);
  const cityLine = region ? `${city}, ${region} ${postal}`.trim() : `${city} ${postal}`.trim();
  if (cityLine) lines.push(cityLine);
  if (country && !omittedCountries.has(country.toLowerCase())) lines.push(country);
  preview.replaceChildren();
  if (!lines.length) {
    preview.textContent = "The label preview will appear here.";
    return;
  }
  lines.forEach((text, index) => {
    if (index) preview.append(document.createElement("br"));
    if (index === 0) {
      const strong = document.createElement("strong");
      strong.textContent = text;
      preview.append(strong);
    } else {
      preview.append(document.createTextNode(text));
    }
  });
}

function tagYears() {
  const yearList = document.getElementById("year-tag-list");
  if (!yearList) return [];
  return Array.from(yearList.querySelectorAll(".tag")).map((tag) => Number(tag.dataset.year));
}

function yearTag(year) {
  const tag = document.createElement("span");
  tag.className = "tag";
  tag.dataset.year = String(year);
  const label = document.createElement("span");
  label.textContent = String(year);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "tag-remove";
  remove.setAttribute("aria-label", `Remove ${year}`);
  remove.textContent = "×";
  remove.addEventListener("click", () => {
    tag.remove();
    syncYearField();
  });
  tag.append(label, remove);
  return tag;
}

function syncYearField() {
  const yearList = document.getElementById("year-tag-list");
  const yearsField = document.getElementById("years");
  if (!yearList || !yearsField) return;
  const years = tagYears().sort((left, right) => left - right);
  yearList.replaceChildren();
  years.forEach((year) => yearList.append(yearTag(year)));
  yearsField.value = years.join(", ");
}

function fillYearTags(text) {
  const yearList = document.getElementById("year-tag-list");
  const yearsField = document.getElementById("years");
  if (!yearList || !yearsField) return;
  yearList.replaceChildren();
  String(text || "")
    .replaceAll(";", ",")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean)
    .forEach((year) => yearList.append(yearTag(Number(year))));
  syncYearField();
}

function addYearFromEntry() {
  const yearEntry = document.getElementById("year-entry");
  if (!yearEntry) return;
  const text = yearEntry.value.trim();
  if (!text) return;
  if (!/^\d{4}$/.test(text)) {
    yearEntry.setCustomValidity("A card year must be a whole number.");
    yearEntry.reportValidity();
    return;
  }
  const year = Number(text);
  const earliest = Number(yearEntry.min);
  const latest = Number(yearEntry.max);
  if (!Number.isInteger(year) || year < earliest || year > latest) {
    yearEntry.setCustomValidity(`A card year must be from ${earliest} through ${latest}.`);
    yearEntry.reportValidity();
    return;
  }
  yearEntry.setCustomValidity("");
  if (!tagYears().includes(year)) {
    document.getElementById("year-tag-list").append(yearTag(year));
    syncYearField();
  }
  yearEntry.value = "";
  yearEntry.focus();
}

function fillAddressForm(data) {
  ["name", "line1", "line2", "city", "region", "postal_code", "country", "notes"].forEach((key) => {
    const field = document.getElementById(key);
    if (field) field.value = data[key] || "";
  });
  fillYearTags(data.years || "");
  const form = document.getElementById("address-form");
  if (form && data.action) form.action = data.action;
  refreshPreview();
}

function bindAddressForm() {
  const form = document.getElementById("address-form");
  if (!form) return;
  form.querySelectorAll("input, textarea").forEach((element) => {
    element.addEventListener("input", refreshPreview);
  });
  refreshPreview();

  const yearList = document.getElementById("year-tag-list");
  const yearEntry = document.getElementById("year-entry");
  const yearAdd = document.getElementById("year-add");
  if (!yearList || !yearEntry) return;
  yearList.querySelectorAll(".tag-remove").forEach((button) => {
    button.addEventListener("click", () => {
      button.closest(".tag").remove();
      syncYearField();
    });
  });
  yearEntry.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addYearFromEntry();
    }
  });
  if (yearAdd) yearAdd.addEventListener("click", addYearFromEntry);
  yearEntry.addEventListener("input", () => {
    const digits = yearEntry.value.replace(/\D/g, "").slice(0, 4);
    if (digits.length < 4) {
      yearEntry.value = digits;
      return;
    }
    const earliest = Number(yearEntry.min);
    const latest = Number(yearEntry.max);
    const year = Number(digits);
    if (year > latest) yearEntry.value = String(latest);
    else if (year < earliest) yearEntry.value = String(earliest);
    else yearEntry.value = digits;
  });
}

bindAddressForm();
