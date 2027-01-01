// Topics of Chat: chats that belong together, with instructions of their own and a folder, if you like.
import { h, icon, toast } from "./util.js";
import { post } from "./state.js";
import { showSheet } from "./sheets.js";
import { folderOf, folderSheet } from "./folders.js";

/** A new topic, or a change to one. done(id): after it was saved or deleted. */
export function topicSheet(topic, done) {
  let folder = topic?.folder || "";
  const name = h("input", { type: "text", value: topic?.name || "", maxlength: 60, placeholder: "My flat", autocomplete: "off" });
  const text = h("textarea", { rows: 6, value: topic?.text || "", maxlength: 8000, placeholder: "What the model should know and do in these chats. For example: I rent a flat in Leipzig. Answer in plain words, and say which paper it comes from." });
  const place = h("div", { class: "row small" }), body = h("div", { class: "leaving" });
  const sheet = showSheet(topic ? "Topic" : "New topic", [body]);
  const draw = () => {
    place.replaceChildren(icon("files"), h("span", { class: "grow" }, folder ? `New chats ask the folder ${folderOf(folder)?.name || "that you chose"}` : "No folder"),
      folder && h("button", { class: "quiet small", onclick: () => { folder = ""; draw(); } }, "Take it out"),
      h("button", { class: "small", onclick: () => folderSheet(() => folder, (id) => { folder = id; again(); }) }, folder ? "Another one" : "Add a folder"));
  };
  const again = () => topicSheet({ ...topic, name: name.value, text: text.value, folder }, done);      // the sheet of the folders took the place of this one
  const save = async () => { const made = await post("topics", { do: "save", id: topic?.id || "", name: name.value, text: text.value, folder }); if (made) { sheet.close(); done(made.id); } };
  let sure = false;
  const drop = h("button", { class: "danger", onclick: async () => { if (!sure) { sure = true; drop.textContent = "Press again. The chats stay"; return; } if (await post("topics", { do: "drop", id: topic.id })) { sheet.close(); done(""); } } }, "Delete the topic");
  name.addEventListener("keydown", (event) => { if (event.key === "Enter") save(); });
  body.replaceChildren(h("p", {}, "A topic keeps chats together. Its instructions count in all of them."), h("label", {}, "Name", name), h("label", {}, "Instructions for these chats (you can leave this out)", text), place,
    h("p", { class: "small muted" }, "Topics stay on this PC. They are not synced, and the phone shows the chats without them."),
    h("div", { class: "row" }, topic?.id && drop, h("span", { class: "grow" }), h("button", { onclick: () => sheet.close() }, "Cancel"), h("button", { class: "main", onclick: save }, "Save")));
  draw(); name.focus();
}

/** Where chats should go. done(): after they moved. */
export function moveSheet(topics, chats, done) {
  const now = topics.find((t) => chats.every((c) => t.chats.includes(c)))?.id || "", many = chats.length > 1;
  const body = h("div", { class: "leaving" }), sheet = showSheet(many ? `Move ${chats.length} chats` : "Move this chat", [body]);
  const put = (id, name) => async () => {
    if (!await post("topics", { do: "put", id, chats })) return;
    sheet.close(); done();
    toast(id ? `${many ? `${chats.length} chats are` : "The chat is"} in ${name} now.` : `${many ? "The chats are" : "The chat is"} in no topic now.`);
  };
  body.replaceChildren(...[topics.length === 0 && h("p", {}, "A topic keeps chats together, with instructions of their own."),
    ...topics.map((t) => h("div", { class: "setting" }, h("div", { class: "grow" }, h("b", {}, t.name), h("div", { class: "small muted" }, `${t.chats.length} ${t.chats.length === 1 ? "chat" : "chats"}`)),
      t.id === now ? h("button", { onclick: put("", "") }, "Take it out") : h("button", { class: "main", onclick: put(t.id, t.name) }, "Move here"))),
    h("div", { class: "row" }, h("button", { class: topics.length ? "" : "main", onclick: () => topicSheet(null, (id) => id && put(id, "the new topic")()) }, icon("plus"), "New topic"), h("span", { class: "grow" }), h("button", { onclick: () => sheet.close() }, "Cancel"))].filter(Boolean));
}
