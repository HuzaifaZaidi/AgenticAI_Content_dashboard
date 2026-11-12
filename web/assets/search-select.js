import { h, clear } from "./dom.js";

/**
 * Searchable selectbox.
 *
 * options: [{ value, label }]; value is compared as a string.
 * onChange receives the chosen value ("" means the empty/placeholder item).
 */
let closeOpenList = null;

export function searchSelect({ id, options, value, placeholder = "", onChange }) {
  const host = h("div", { class: "search-select" });
  const list = h("ul", {
    id: `${id}-listbox`,
    class: "search-select-list",
    role: "listbox",
    hidden: true,
  });
  const input = h("input", {
    type: "text",
    id,
    class: "search-select-input",
    role: "combobox",
    autocomplete: "off",
    spellcheck: "false",
    "aria-expanded": "false",
    "aria-controls": `${id}-listbox`,
    "aria-autocomplete": "list",
  });

  let selected =
    options.find((option) => String(option.value) === String(value)) || null;
  let activeIndex = -1;
  let filtered = options;

  const selectedLabel = () => (selected ? selected.label : placeholder);
  input.value = selectedLabel();

  function close() {
    list.hidden = true;
    input.setAttribute("aria-expanded", "false");
    activeIndex = -1;
    if (closeOpenList === close) closeOpenList = null;
  }

  function open() {
    if (closeOpenList && closeOpenList !== close) closeOpenList();
    closeOpenList = close;
    filtered = filterOptions();
    renderList();
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function filterOptions() {
    const query =
      input.value === selectedLabel() ? "" : input.value.trim();
    if (!query) return options;
    const needle = query.toLowerCase();
    return options.filter((option) =>
      option.label.toLowerCase().includes(needle)
    );
  }

  function renderList() {
    clear(list);
    if (!filtered.length) {
      list.append(h("li", { class: "search-select-empty" }, "No matches"));
      return;
    }
    filtered.forEach((option, index) => {
      const isSelected =
        selected !== null &&
        String(selected.value) === String(option.value);
      const node = h(
        "li",
        {
          class:
            `search-select-option${isSelected ? " selected" : ""}` +
            `${index === activeIndex ? " active" : ""}`,
          role: "option",
          "aria-selected": isSelected ? "true" : "false",
        },
        option.label
      );
      node.addEventListener("mousedown", (event) => {
        event.preventDefault();
        choose(option);
      });
      node.addEventListener("mousemove", () => {
        activeIndex = index;
        updateActive();
      });
      list.append(node);
    });
  }

  function firstNavigableIndex() {
    const index = filtered.findIndex(
      (option) => String(option.value) !== ""
    );
    return index === -1 ? 0 : index;
  }

  function updateActive() {
    [...list.children].forEach((child, index) => {
      child.classList.toggle("active", index === activeIndex);
    });
    const active = list.children[activeIndex];
    if (active && active.scrollIntoView) {
      active.scrollIntoView({ block: "nearest" });
    }
  }

  function choose(option) {
    selected = option;
    input.value = option.label;
    close();
    onChange(option.value);
  }

  input.addEventListener("focus", () => {
    input.select();
    open();
  });

  input.addEventListener("input", open);

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (list.hidden) open();
      activeIndex =
        activeIndex < 0
          ? firstNavigableIndex()
          : Math.min(activeIndex + 1, filtered.length - 1);
      updateActive();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (list.hidden) open();
      activeIndex =
        activeIndex < 0
          ? filtered.length - 1
          : Math.max(activeIndex - 1, 0);
      updateActive();
    } else if (event.key === "Enter") {
      if (!list.hidden && filtered[activeIndex]) {
        event.preventDefault();
        choose(filtered[activeIndex]);
      }
    } else if (event.key === "Escape") {
      input.value = selectedLabel();
      close();
    }
  });

  input.addEventListener("blur", () => {
    window.setTimeout(() => {
      const typed = input.value.trim();
      if (typed && typed !== selectedLabel().trim()) {
        const exact = options.find(
          (option) => option.label.toLowerCase() === typed.toLowerCase()
        );
        if (exact) {
          choose(exact);
          return;
        }
      }
      input.value = selectedLabel();
      close();
    }, 120);
  });

  host.append(input, list);
  return host;
}
