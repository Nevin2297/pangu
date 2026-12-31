import { useEffect, useState } from "react";
import { api, copyText, rupees, saveGroup } from "./helpers.js";

export default function Group({ id }) {
  const [group, setGroup] = useState(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let open = true;
    const load = () =>
      api(`/groups/${id}`)
        .then((g) => {
          if (!open) return;
          setGroup(g);
          saveGroup(g);
        })
        .catch((e) => open && setError(e.message));
    load();
    // Friends may be adding expenses too, so refresh when the person comes back.
    window.addEventListener("focus", load);
    return () => {
      open = false;
      window.removeEventListener("focus", load);
    };
  }, [id]);

  // Every change returns the updated group, so one function handles them all.
  async function change(path, method, data) {
    setError("");
    try {
      setGroup(await api(`/groups/${id}${path}`, method, data));
      return true;
    } catch (problem) {
      setError(problem.message);
      return false;
    }
  }

  async function copyLink() {
    try {
      await copyText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (problem) {
      setError(problem.message);
    }
  }

  if (!group) return <p className={error ? "error" : ""} role="status">{error || "Loading…"}</p>;

  const nameOf = (memberId) => group.members.find((m) => m.id === memberId).name;

  return (
    <>
      <div className="title">
        <div>
          <h1>{group.name}</h1>
          <p>{group.members.length} people, {rupees(group.total)} spent</p>
        </div>
        <div className="actions">
          <button className="second" onClick={copyLink}>{copied ? "Link copied" : "Copy link"}</button>
          <a className="button" target="_blank" rel="noreferrer"
            href={`https://wa.me/?text=${encodeURIComponent(`Add your expenses for ${group.name}: ${window.location.href}`)}`}>
            Share on WhatsApp
          </a>
        </div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      <div className="columns">
        <div>
          <section className="sheet">
            <h2>Who pays whom</h2>
            {group.settlements.length === 0 ? (
              <p>{group.expenses.length ? "All settled. Nobody owes anything." : "Add the first expense to see this."}</p>
            ) : (
              <ul className="lines">
                {group.settlements.map((s) => (
                  <li key={`${s.from}-${s.to}`}>
                    <span><b>{nameOf(s.from)}</b> pays <b>{nameOf(s.to)}</b></span>
                    <span className="money">{rupees(s.amount)}</span>
                    <button className="plain" aria-label={`Mark ${nameOf(s.from)}'s payment to ${nameOf(s.to)} as paid`}
                      onClick={() => change("/payments", "POST", { from: s.from, to: s.to, amount: (s.amount / 100).toFixed(2) })}>
                      Mark paid
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section>
            <h2>Entries</h2>
            {group.expenses.length === 0 && <p>Nothing here yet.</p>}
            <ul className="lines">
              {group.expenses.map((e) => (
                <li key={e.id}>
                  <span>
                    {e.kind === "payment" ? (
                      <b>{nameOf(e.paid_by)} paid back {nameOf(e.split_between[0])}</b>
                    ) : (
                      <>
                        <b>{e.description}</b>
                        <small>
                          {nameOf(e.paid_by)} paid, split between{" "}
                          {e.split_between.length === group.members.length
                            ? "everyone"
                            : e.split_between.map(nameOf).join(", ")}
                        </small>
                      </>
                    )}
                  </span>
                  <span className="money">{rupees(e.amount)}</span>
                  <button className="plain" aria-label={`Delete ${e.description}, ${rupees(e.amount)}`}
                    onClick={() => window.confirm("Delete this entry?") && change(`/expenses/${e.id}`, "DELETE")}>
                    Delete
                  </button>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <div>
          <ExpenseForm members={group.members} onAdd={(data) => change("/expenses", "POST", data)} />
          <People members={group.members} onAdd={(name) => change("/members", "POST", { name })} />
        </div>
      </div>
    </>
  );
}

function ExpenseForm({ members, onAdd }) {
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [paidBy, setPaidBy] = useState(members[0].id);
  // Remember who is left out, so that new members are included by default.
  const [leftOut, setLeftOut] = useState([]);
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    const added = await onAdd({
      description,
      amount,
      paid_by: paidBy,
      split_between: members.map((m) => m.id).filter((i) => !leftOut.includes(i)),
    });
    if (added) {
      setDescription("");
      setAmount("");
      setLeftOut([]);
    }
    setBusy(false);
  }

  return (
    <form className="sheet" onSubmit={submit}>
      <h2>Add an expense</h2>
      <label>
        What was it for?
        <input value={description} maxLength={80} placeholder="Dinner" required
          onChange={(e) => setDescription(e.target.value)} />
      </label>
      <div className="pair">
        <label>
          Amount in ₹
          <input value={amount} inputMode="decimal" placeholder="600" required
            onChange={(e) => setAmount(e.target.value)} />
        </label>
        <label>
          Who paid?
          <select value={paidBy} onChange={(e) => setPaidBy(Number(e.target.value))}>
            {members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </label>
      </div>
      <fieldset>
        <legend>Split equally between</legend>
        <div className="checks">
          {members.map((m) => (
            <label key={m.id}>
              <input type="checkbox" checked={!leftOut.includes(m.id)}
                onChange={(e) => setLeftOut(e.target.checked ? leftOut.filter((i) => i !== m.id) : [...leftOut, m.id])} />
              {m.name}
            </label>
          ))}
        </div>
      </fieldset>
      <button disabled={busy || leftOut.length === members.length}>Add expense</button>
    </form>
  );
}

function People({ members, onAdd }) {
  const [name, setName] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (await onAdd(name)) setName("");
  }

  return (
    <section>
      <h2>People</h2>
      <ul className="lines">
        {members.map((m) => (
          <li key={m.id}>
            <span>{m.name}</span>
            <span className={`money ${m.balance < 0 ? "owes" : m.balance > 0 ? "gets" : ""}`}>
              {m.balance === 0 ? "settled" : `${m.balance < 0 ? "owes" : "gets"} ${rupees(Math.abs(m.balance))}`}
            </span>
          </li>
        ))}
      </ul>
      <form className="inline" onSubmit={submit}>
        <input value={name} maxLength={30} aria-label="New person's name" placeholder="Name" required
          onChange={(e) => setName(e.target.value)} />
        <button className="second">Add person</button>
      </form>
    </section>
  );
}
