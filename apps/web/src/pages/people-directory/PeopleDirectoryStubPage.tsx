import { Link } from "react-router-dom";
import { PEOPLE_DIR } from "./constants";

type Props = {
  title: string;
  eyebrow?: string;
  body: React.ReactNode;
  links?: { href: string; label: string }[];
};

export default function PeopleDirectoryStubPage({ title, eyebrow = "Directory", body, links }: Props) {
  return (
    <>
      <div>
        <div className="pd-eyebrow">{eyebrow}</div>
        <h1 className="pd-title">{title}</h1>
      </div>
      <div className="pd-card pd-sub">{body}</div>
      {links?.length ? (
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          {links.map((l) => (
            <Link key={l.href} to={l.href} className="pd-link">
              {l.label}
            </Link>
          ))}
        </div>
      ) : null}
      <Link to={PEOPLE_DIR.overview} className="pd-link">
        ← Back to overview
      </Link>
    </>
  );
}
