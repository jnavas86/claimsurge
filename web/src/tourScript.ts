import source from '../../docs/design/tour-script.md?raw';

// The guided tour's words, read from the approved script so the two can't differ. Straight quotes are shown curly, as
// elsewhere in the app.
export type Part = { label: string; text: string }; // Do, Notice, Notice too, Then or Today
export type Step = { title: string; role: string; parts: Part[] };

type Section = { heading: string; lines: Part[] };

const curly = (text: string) => text.replace(/"([^"]*)"/g, '“$1”').replace(/'/g, '’');

const SECTIONS: Section[] = curly(source)
  .split(/^## /m)
  .slice(1)
  .map((chunk) => {
    const [heading, ...rest] = chunk.split('\n');
    const lines = rest.flatMap((line) => {
      const found = /^([A-Z][A-Za-z ]+): (.+)$/.exec(line.trim());
      return found ? [{ label: found[1], text: found[2] }] : [];
    });
    return { heading: heading.trim(), lines };
  });

const section = (heading: string) => SECTIONS.find((each) => each.heading === heading)!;
const value = (from: Section, label: string) => from.lines.find((line) => line.label === label)!.text;
// Words in brackets after a button's are notes for the build, such as "(runs Reset demo)".
const button = (text: string) => text.replace(/\s*\([^)]*\)\s*$/, '');

const opening = section('Opening');
export const OPENING = {
  title: value(opening, 'Title'),
  text: value(opening, 'Text'),
  small: value(opening, 'Small print'),
  start: button(value(opening, 'Button')),
};

export const STEPS: Step[] = SECTIONS.filter((each) => each.heading.startsWith('Step ')).map((step) => ({
  title: step.heading.replace(/^Step \d+\. /, ''),
  role: value(step, 'Role'),
  // "Points at" is a note for the build (TourPointer.tsx), and isn't shown.
  parts: step.lines.filter((line) => line.label !== 'Role' && line.label !== 'Points at'),
}));

const closing = section('Closing');
const [explore, again] = value(closing, 'Buttons').split(' · ').map(button);
export const CLOSING = {
  title: value(closing, 'Title'),
  text: value(closing, 'Text'),
  small: value(closing, 'Small print'),
  explore,
  again,
};
