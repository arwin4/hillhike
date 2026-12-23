import type { Meta, StoryObj } from '@storybook/react-vite';
import { useState } from 'react';
import FilterMenu from './FilterMenu';
import { areas, loops, reliefs } from '../stories/fixtures';
import type { Filters } from '../model';

const data = { areas, loops, reliefs } as never;
function Live({ start }: { start: Filters }) {
  const [f, setF] = useState(start);
  return <div className="listhead"><h2>Steepest loops</h2><FilterMenu data={data} filters={f} onFilters={setF} /></div>;
}
const meta: Meta = { title: 'FilterMenu', parameters: { layout: 'padded' } };
export default meta;
type Story = StoryObj;
export const Empty: Story = { render: () => <Live start={{ len: '', climb: [] }} /> };
export const OneSet: Story = { render: () => <Live start={{ len: '', climb: [0, 1] }} /> };
