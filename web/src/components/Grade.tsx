import { GRADES, gradeOf } from '../model';
import './Grade.css';

/** A loop's steepness grade: four upright bars filled to its level, and the word. */
export default function Grade({ mPerKm, word = true }: { mPerKm: number; word?: boolean }) {
  const g = gradeOf(mPerKm), name = GRADES[g].name;
  return (
    <span className="grade" role="img" aria-label={`${name}, ${g + 1} of 4`}>
      <span className="bars" aria-hidden="true">{GRADES.map((_, i) => <i key={i} className={i <= g ? 'on' : ''} />)}</span>
      {word && <span aria-hidden="true">{name}</span>}
    </span>
  );
}
