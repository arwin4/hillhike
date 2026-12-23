import Grade from './Grade';
import type { Meta, StoryObj } from '@storybook/react-vite';
import Logo from './Logo';
import StartIcon from './StartIcon';
import Profile from './Profile';
import UnitToggle from './UnitToggle';
import { detail, loops } from '../stories/fixtures';

// The small shared pieces.
const meta = { title: 'Basics', component: Logo } satisfies Meta<typeof Logo>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Bar: Story = {
  render: () => (
    <header className="bar" style={{ position: 'static' }}>
      <a className="brand" href="#top" aria-label="Too Flat"><Logo /></a>
      <UnitToggle />
    </header>
  ),
};
export const StartSigns: Story = {
  render: () => <p className="meta"><StartIcon kind="car park" />Leatherhead Downs <StartIcon kind="station" />Gomshall</p>,
};
export const SteepnessGrades: Story = {
  render: () => <p style={{ display: 'grid', gap: 8 }}>{[18, 28, 40, 62].map(m => <Grade key={m} mPerKm={m} />)}</p>,
};
export const ElevationProfile: Story = { render: () => <Profile ele={detail.ele} km={loops[0].km} /> };
export const Buttons: Story = {
  render: () => (
    <div className="actions">
      <a className="btn primary wide" href="#top">Download GPX</a>
      <button type="button" className="btn">Directions to start</button>
      <button type="button" className="btn">Share</button>
    </div>
  ),
};
