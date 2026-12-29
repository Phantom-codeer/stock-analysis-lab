import { plus, when } from "../format";
import { Mood } from "../ui";

export type Tone = "Positive" | "Negative" | "Neutral" | "No news";
export type Headline = { title: string; source: string; tone: Tone; score: number; link: string | null; published: string | null };
export type Scope = { title: string; score: number; n: number; positive: number; negative: number; neutral: number; label: Tone; daily: { date: string; tone: number; count: number }[]; rows: Headline[] };

export const ToneMark = ({ tone }: { tone: Tone }) => <Mood text={tone} />;

export function Headlines({ rows }: { rows: Headline[] }) {
  if (!rows.length) return <p className="tile none">No headlines here right now. The feeds may be slow, or the company is rarely in the news.</p>;
  return (
    <ul className="headlines">{rows.map((h, i) => (
      <li key={i}>
        <span className="tone"><ToneMark tone={h.tone} /><b>{plus(h.score)}</b></span>
        <span className="headline">{h.link ? <a href={h.link} target="_blank" rel="noreferrer noopener">{h.title}</a> : h.title}</span>
        <span className="from">{h.source}<i>, </i><br />{when(h.published)}</span>
      </li>
    ))}</ul>
  );
}
