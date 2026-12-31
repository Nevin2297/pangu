import { useState } from "react";
import { api, saveGroup, savedGroups } from "./helpers.js";

export default function Home() {
  const [name, setName] = useState("");
  const [members, setMembers] = useState(["", "", ""]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const groups = savedGroups();

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const group = await api("/groups", "POST", {
        name,
        members: members.filter((m) => m.trim()),
      });
      saveGroup(group);
      window.location.hash = `/g/${group.id}`;
    } catch (problem) {
      setError(problem.message);
      setBusy(false);
    }
  }

  return (
    <div className="home">
      <section>
        <h1>Who owes whom? Sorted.</h1>
        <p className="lead">
          Add what each person paid for the trip, the room or the biriyani. Pangu works out the
          payments that settle it.
        </p>
        {groups.length > 0 && (
          <nav aria-label="Your groups">
            <h2>Your groups</h2>
            <ul className="lines">
              {groups.map((g) => (
                <li key={g.id}><a href={`#/g/${g.id}`}>{g.name}</a></li>
              ))}
            </ul>
          </nav>
        )}
      </section>

      <form className="sheet" onSubmit={create}>
        <h2>Start a group</h2>
        <label>
          Group name
          <input value={name} maxLength={50} placeholder="Munnar trip" required
            onChange={(e) => setName(e.target.value)} />
        </label>
        <fieldset>
          <legend>People</legend>
          {members.map((member, i) => (
            <input key={i} value={member} maxLength={30} aria-label={`Person ${i + 1}`}
              placeholder={`Person ${i + 1}`} required={i < 2}
              onChange={(e) => setMembers(members.map((m, j) => (j === i ? e.target.value : m)))} />
          ))}
          {members.length < 30 && (
            <button type="button" className="plain" onClick={() => setMembers([...members, ""])}>
              Add another person
            </button>
          )}
        </fieldset>
        {error && <p className="error" role="alert">{error}</p>}
        <button disabled={busy}>{busy ? "Creating…" : "Create group"}</button>
      </form>
    </div>
  );
}
