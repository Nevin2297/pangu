export async function api(path, method = "GET", data) {
  let reply;
  try {
    reply = await fetch(`/api${path}`, {
      method,
      headers: data ? { "Content-Type": "application/json" } : undefined,
      body: data ? JSON.stringify(data) : undefined,
    });
  } catch {
    throw new Error("Can't reach the server. Check your internet and try again.");
  }
  const result = await reply.json().catch(() => null);
  if (!reply.ok || !result) {
    throw new Error(result?.error || "Something went wrong on the server. Try again.");
  }
  return result;
}

// The API sends money as paise: 20000 means ₹200.
export function rupees(paise) {
  return (paise / 100).toLocaleString("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: paise % 100 ? 2 : 0,
  });
}

export function savedGroups() {
  try {
    return JSON.parse(localStorage.getItem("pangu-groups")) || [];
  } catch {
    return [];
  }
}

export function saveGroup({ id, name }) {
  try {
    const others = savedGroups().filter((g) => g.id !== id);
    localStorage.setItem("pangu-groups", JSON.stringify([{ id, name }, ...others].slice(0, 8)));
  } catch {
    // Private browsing can block storage. The group link still works.
  }
}

export async function copyText(text) {
  if (navigator.clipboard) return navigator.clipboard.writeText(text);
  // Browsers only allow navigator.clipboard on HTTPS, so use the older way on HTTP.
  const box = document.createElement("textarea");
  box.value = text;
  document.body.append(box);
  box.select();
  const copied = document.execCommand("copy");
  box.remove();
  if (!copied) throw new Error("Couldn't copy. Copy the link from the address bar.");
}
