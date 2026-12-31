import { useEffect, useState } from "react";
import Group from "./Group.jsx";
import Home from "./Home.jsx";

const groupInLink = () => window.location.hash.match(/^#\/g\/([\w-]+)$/)?.[1];

export default function App() {
  const [groupId, setGroupId] = useState(groupInLink);

  useEffect(() => {
    const update = () => {
      setGroupId(groupInLink());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  return (
    <>
      <header>
        <a className="logo" href="#/">Pangu</a>
        {groupId && <a href="#/">New group</a>}
      </header>
      <main>{groupId ? <Group key={groupId} id={groupId} /> : <Home />}</main>
      <footer>
        Built by Nevin Shynu. Anyone with a group's link can see and edit that group.
      </footer>
    </>
  );
}
