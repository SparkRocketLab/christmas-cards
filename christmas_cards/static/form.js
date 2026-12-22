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

function yearBounds() {
  const box = document.querySelector(".tag-box");
  return {
    earliest: Number(box && box.dataset.earliest),
    latest: Number(box && box.dataset.latest),
  };
}

function yearChoice(year) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "year-choice";
  button.dataset.year = String(year);
  button.setAttribute("aria-label", `Add ${year}`);
  button.textContent = String(year);
  button.addEventListener("click", () => addYear(year));
  return button;
}

function refreshYearChoices() {
  const choices = document.getElementById("year-choices");
  if (!choices) return;
  const { earliest, latest } = yearBounds();
  const selected = new Set(tagYears());
  choices.replaceChildren();
  for (let year = earliest; year <= latest; year += 1) {
    if (!selected.has(year)) choices.append(yearChoice(year));
  }
}

function addYear(year) {
  const yearList = document.getElementById("year-tag-list");
  if (!yearList || tagYears().includes(year)) return;
  yearList.append(yearTag(year));
  syncYearField();
}

function syncYearField() {
  const yearList = document.getElementById("year-tag-list");
  const yearsField = document.getElementById("years");
  if (!yearList || !yearsField) return;
  const years = tagYears().sort((left, right) => left - right);
  yearList.replaceChildren();
  years.forEach((year) => yearList.append(yearTag(year)));
  yearsField.value = years.join(", ");
  refreshYearChoices();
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
  if (!yearList) return;
  yearList.querySelectorAll(".tag-remove").forEach((button) => {
    button.addEventListener("click", () => {
      button.closest(".tag").remove();
      syncYearField();
    });
  });
  refreshYearChoices();
}

bindAddressForm();
