const $ = (id) => document.getElementById(id);
let pages = [],
  current,
  serial = 0;
function add(parent, tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  parent.append(el);
  return el;
}
async function api(url, options) {
  const r = await fetch("/api/" + url, options);
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string" ? data.detail : "Invalid request",
    );
  return data;
}
function error(e) {
  $("alert").textContent = e.message;
}
function select(id) {
  display(id).catch(error);
}
async function display(id) {
  const token = ++serial;
  const p = await api("pages/" + id);
  if (token !== serial) return;
  current = p;
  const group = pages.filter((x) => x.doc === p.doc);
  $("name").textContent = p.name;
  $("number").textContent = p.number + " / " + group.length;
  $("prev").disabled = p.number === 1;
  $("next").disabled = p.number === group.length;
  $("prev").onclick = () => select(group[p.number - 2].id);
  $("next").onclick = () => select(group[p.number].id);
  $("image").src = $("zoom").href = "/api/pages/" + id + "/image";
  $("source").textContent = p.source;
  $("warning").textContent =
    p.source === "OCR"
      ? "Scan detected. Double-check digits and dates."
      : "Rule-based extraction · current page only";
  $("fields").replaceChildren();
  for (const f of p.fields) {
    const box = add($("fields"), "div", "");
    box.className = "field";
    add(box, "span", f.label);
    add(box, "b", f.value);
  }
  if (!p.fields.length)
    add($("fields"), "p", "No recognised labels. Review the extracted text.");
  $("body").textContent = p.body;
  for (const btn of $("list").children)
    btn.className = btn.dataset.doc === p.doc ? "picked" : "";
}
async function refresh(last = false) {
  const data = await api("documents");
  pages = data.pages;
  const docs = [...new Set(pages.map((p) => p.doc))];
  $("stats").textContent =
    docs.length +
    " documents · " +
    pages.length +
    " pages · " +
    pages.filter((p) => p.source === "OCR").length +
    " OCR pages";
  $("consent").disabled = !data.configured;
  $("config").textContent = data.configured
    ? "AI draft available. Verify citations."
    : "Local search enabled. Set OPENAI_API_KEY and OPENAI_MODEL to enable AI drafts.";
  $("list").replaceChildren();
  for (const doc of docs) {
    const group = pages.filter((p) => p.doc === doc);
    const btn = add($("list"), "button", group[0].name);
    btn.dataset.doc = doc;
    btn.onclick = () => select(group[0].id);
    add(
      btn,
      "span",
      group.length +
        " pg · " +
        (group.some((x) => x.source === "OCR") ? "OCR" : "Text") +
        " · " +
        doc.slice(0, 6),
    );
  }
  if (pages.length) await display(last ? pages.at(-1).id : pages[0].id);
}
$("import").onclick = () => $("file").click();
$("file").onchange = async () => {
  const file = $("file").files[0];
  if (!file) return;
  $("import").disabled = true;
  $("alert").textContent = "Reading PDF and indexing pages…";
  try {
    if (file.size > 5000000) throw Error("Maximum PDF size is 5 MB.");
    const data = await api("documents?name=" + encodeURIComponent(file.name), {
      method: "POST",
      headers: { "Content-Type": "application/pdf" },
      body: file,
    });
    if (data.added) {
      $("results").hidden = true;
      await refresh(true);
    }
    $("alert").textContent = data.added
      ? "Document indexed."
      : "Already indexed. Duplicate skipped.";
  } catch (e) {
    error(e);
  } finally {
    $("file").value = "";
    $("import").disabled = false;
  }
};
function evidence(box, label, p) {
  const btn = add(box, "button", label);
  add(
    btn,
    "span",
    p.name +
      " · page " +
      p.number +
      " · " +
      p.source +
      " · " +
      p.doc.slice(0, 6) +
      " ↗",
  );
  btn.onclick = () => {
    select(p.id);
    $("name").scrollIntoView({ block: "center" });
  };
}
document.querySelector("form").onsubmit = async (e) => {
  e.preventDefault();
  const cloud_consent = $("consent").checked;
  $("consent").checked = false;
  $("find").disabled = true;
  $("results").hidden = true;
  $("alert").textContent = "Searching…";
  try {
    const data = await api("search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: $("query").value, cloud_consent }),
    });
    $("alert").textContent = "";
    $("answer").replaceChildren();
    $("hits").replaceChildren();
    if (!data.hits.length)
      add(
        $("hits"),
        "p",
        "No matching evidence. Try a document identifier or a different question.",
      );
    else {
      if (data.draft) {
        add($("answer"), "h3", "AI draft · verify before use");
        add($("answer"), "p", data.draft.answer);
        for (const f of data.draft.facts)
          evidence(
            $("answer"),
            f.label + " · " + f.value + " — “" + f.quote + "”",
            data.hits.find((p) => p.id === f.page_id),
          );
      } else if (cloud_consent)
        add(
          $("answer"),
          "p",
          "No verified draft available. Review the matching pages.",
        );
      for (const p of data.hits) evidence($("hits"), p.quote, p);
      await display(data.hits[0].id);
    }
    $("results").hidden = false;
  } catch (e) {
    error(e);
  } finally {
    $("find").disabled = false;
  }
};
for (const btn of document.querySelectorAll(".examples button"))
  btn.onclick = () => {
    if ($("find").disabled) return;
    $("consent").checked = false;
    $("query").value = btn.textContent;
    document.querySelector("form").requestSubmit();
  };
$("clear").onclick = () => {
  $("query").value = "";
  $("results").hidden = true;
};
$("export").onclick = () => {
  if (!current) return;
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(current, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download =
    "folio-" + current.doc.slice(0, 8) + "-p" + current.number + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
};
refresh().catch(error);
