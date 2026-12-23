import { GRADES, gradeOf } from '../model';
import './Grade.css';

/** A loop's steepness grade: four upright bars filled to its level, and the word. */
export default function Grade({ mPerKm, level, word = true }: { mPerKm?: number; level?: number; word?: boolean }) {
  const g = level ?? gradeOf(mPerKm ?? 0), name = GRADES[g].name;
  return (
    <span className="grade" role="img" aria-label={`${name}, ${g + 1} of 4`}>
      <span className="bars" aria-hidden="true">{GRADES.map((_, i) => <i key={i} className={i <= g ? 'on' : ''} />)}</span>
      {word && <span aria-hidden="true">{name}</span>}
    </span>
  );
}
