import { useState } from 'react';
import type { Meta, StoryObj } from '@storybook/react-vite';
import MakeFlow from './MakeFlow';
import type { Spec } from '../model';
import type { Progress } from '../search';
import { made, reliefs } from '../stories/fixtures';

// The "make new loops" step in each of its states.
const rejected = { paved: 0, length: 0, reuse: 0, 'no route': 0 };
const progress = (p: Partial<Progress> & { kept?: number }) => ({ tried: 12, found: 1, rejected, done: false, from: 'Dorking', kept: 2, max: 40, ...p });
const noop = () => {};

function Flow({ start = { len: 'mid', climb: [], exact: false } as Spec, ...rest }: Partial<React.ComponentProps<typeof MakeFlow>> & { start?: Spec }) {
  const [spec, setSpec] = useState<Spec>(start);
  return <MakeFlow origin={{ at: [-0.333, 51.232], label: 'Dorking', mine: false }} makeState="ok" spec={spec} onSpec={setSpec}
    making={null} found={[]} reliefs={reliefs} hovered={null} onPick={noop} onHover={noop} onMake={noop} onStop={noop}
    onAgain={noop} onBack={noop} {...rest} />;
}

const meta = { title: 'Screens/MakeFlow', component: MakeFlow } satisfies Meta<typeof MakeFlow>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Choosing: Story = { args: {} as never, render: () => <Flow /> };
export const ExactSpot: Story = { args: {} as never, render: () => <Flow start={{ len: 'mid', climb: [], exact: true }} /> };
export const ExactSpotPlaced: Story = { args: {} as never, render: () => <Flow start={{ len: 'mid', climb: [], exact: true }} pinLabel="Westhumble" /> };
export const OutsideCoverage: Story = { args: {} as never, render: () => <Flow makeState="outside" onShowRegions={noop} /> };
export const PickingRegion: Story = { args: {} as never, render: () => <Flow makeState="outside" regionPick onEndRegions={noop} /> };
export const Making: Story = { args: {} as never, render: () => <Flow making={progress({})} found={[made]} /> };
export const Done: Story = { args: {} as never, render: () => <Flow making={progress({ done: true })} found={[made]} /> };
export const FellBack: Story = { args: {} as never, render: () => <Flow start={{ len: 'mid', climb: [], exact: true }} making={progress({ done: true, fellBack: true })} found={[made]} /> };
export const NothingFound: Story = { args: {} as never, render: () => <Flow making={progress({ done: true, found: 0, kept: 0, rejected: { ...rejected, paved: 9 } })} hillier={[{ label: 'Try Siebengebirge', go: noop }, { label: 'Try Bergisches Land', go: noop }]} /> };
