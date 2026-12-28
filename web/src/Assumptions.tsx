import { Button, Field, Input, makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import type { Assumption, Results } from './api';
import { useButtonStyles } from './buttons';
import { useLinkStyles } from './links';
import { usePageStyles } from './pageStyles';
import { figure, project, usable, type Assumed } from './projection';
import { color, PHONE } from './theme';

const STATUTE = 'https://m.flsenate.gov/statutes/627.70131';
export const PRODUCTION = 'https://github.com/jnavas86/claimsurge/blob/main/docs/architecture/production.md';

const useStyles = makeStyles({
  section: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '16px' },
  gray: { color: color.gray },
  grid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
    alignItems: 'start',
    gap: '24px 32px',
    width: '100%',
    [PHONE]: { gridTemplateColumns: 'minmax(0, 1fr)' },
  },
  // A soft gray field on the white page, with no border around it. The focus ring is the design's, in ink.
  field: {
    backgroundColor: color.soft,
    minHeight: '44px',
    width: '160px',
    ...shorthands.borderRadius('16px'),
    '::after': { display: 'none' },
    ':focus-within': { outlineStyle: 'solid', outlineWidth: '2px', outlineColor: color.ink, outlineOffset: '2px' },
  },
  // Side by side on a wide screen, one under the other on a narrow one.
  paths: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fit, minmax(min(360px, 100%), 1fr))',
    alignItems: 'start',
    gap: '32px',
    width: '100%',
  },
  steps: { listStyleType: 'none', margin: 0, padding: 0, width: '100%' },
  step: {
    display: 'grid',
    gridTemplateColumns: 'minmax(0, 1fr) auto',
    alignItems: 'center',
    columnGap: '16px',
    padding: '16px 0',
    borderBottom: `1px solid ${color.hairline}`,
  },
  name: { display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '14px' },
  heading: { fontSize: '16px', fontWeight: 500 },
  basis: { fontSize: '13px', color: color.gray },
  minutes: { width: '112px' },
  total: { display: 'flex', justifyContent: 'space-between', gap: '16px', paddingTop: '16px', fontWeight: 500 },
});

/** One path's minutes, step by step, each adjustable. */
function Steps({
  id,
  title,
  steps,
  values,
  onChange,
  total,
}: {
  id: string;
  title: string;
  steps: { step: string; note: string }[];
  values: string[];
  onChange: (values: string[]) => void;
  total: number | null;
}) {
  const styles = useStyles();
  return (
    <div>
      <h3 id={`${id}-title`} tabIndex={-1} className={styles.heading}>
        {title}
      </h3>
      <ul className={styles.steps} aria-labelledby={`${id}-title`}>
        {steps.map((step, i) => (
          <li key={step.step} className={styles.step}>
            <div className={styles.name}>
              <label htmlFor={`${id}-${i}`}>{step.step}</label>
              <span id={`${id}-${i}-note`} className={styles.basis}>
                {step.note}
              </span>
            </div>
            <Input
              id={`${id}-${i}`}
              type="number"
              inputMode="decimal"
              min={0}
              input={{ 'aria-describedby': `${id}-${i}-note` }}
              appearance="filled-lighter"
              className={mergeClasses(styles.field, styles.minutes)}
              contentAfter="min"
              aria-invalid={usable(values[i], 'zero or more') === null}
              value={values[i]}
              onChange={(_, data) => onChange(values.map((old, j) => (j === i ? data.value : old)))}
            />
          </li>
        ))}
      </ul>
      <p className={styles.total}>
        <span>In all</span>
        <span>{figure(total)} minutes</span>
      </p>
    </div>
  );
}

/** Every assumption the projection uses, with where it comes from, and each one adjustable. */
export function Assumptions({
  source,
  values,
  onChange,
  onReset,
}: {
  source: Results['assumptions'];
  values: Assumed;
  onChange: (values: Assumed) => void;
  onReset: () => void;
}) {
  const styles = useStyles();
  const page = usePageStyles();
  const link = useLinkStyles();
  const button = useButtonStyles();
  const { minutes } = project(values, source);

  const field = (label: string, key: keyof Omit<Assumed, 'steps' | 'newSteps'>, basis: Assumption, lowest?: 'zero or more') => (
    <Field
      label={label}
      hint={source.inputs.basis[basis]}
      validationState={usable(values[key], lowest) === null ? 'error' : 'none'}
      validationMessage={usable(values[key], lowest) === null ? 'Enter a number.' : undefined}
    >
      <Input
        type="number"
        inputMode="decimal"
        min={lowest ? 0 : 1}
        step="any"
        appearance="filled-lighter"
        className={styles.field}
        value={values[key]}
        onChange={(_, data) => onChange({ ...values, [key]: data.value })}
      />
    </Field>
  );

  return (
    <section className={styles.section} aria-labelledby="assumptions-title">
      <h2 id="assumptions-title" tabIndex={-1} className={page.section}>
        Assumptions
      </h2>
      <p className={styles.gray}>None of these is measured. Change one and the numbers above follow.</p>
      <div className={styles.grid}>
        {field('Claims from the storm', 'claims', 'claims')}
        {field('Productive minutes a day, one desk adjuster', 'minutesPerDay', 'adjuster_productive_minutes_per_day')}
        <div>
          {field('Days to decide them all in', 'days', 'days_to_decide')}
          <a href={STATUTE} target="_blank" rel="noreferrer" className={link.source}>
            Florida Statutes 627.70131 →
          </a>
        </div>
        {field('Desk adjusters on the storm', 'adjusters', 'desk_adjusters')}
        {field('Today, faster than assumed by (%)', 'faster', 'today_faster_percent', 'zero or more')}
        <div>
          {field(
            'Model cost a claim in production (cents)',
            'productionCents',
            'production_model_cents_per_claim',
            'zero or more',
          )}
          <a href={PRODUCTION} target="_blank" rel="noreferrer" className={link.source}>
            Production estimate →
          </a>
        </div>
      </div>
      <div className={styles.paths}>
        <Steps
          id="today-step"
          title="Today’s path, minutes per claim"
          steps={source.steps.map((step) => ({
            step: step.step,
            note: `${step.basis}. Range ${step.low} to ${step.high}.`,
          }))}
          values={values.steps}
          onChange={(steps) => onChange({ ...values, steps })}
          total={minutes.today}
        />
        <Steps
          id="claimsurge-step"
          title="With ClaimSurge, minutes per claim"
          steps={source.claimsurge_steps.map((step) => ({ step: step.step, note: `${step.basis}.` }))}
          values={values.newSteps}
          onChange={(newSteps) => onChange({ ...values, newSteps })}
          total={minutes.claimsurge}
        />
      </div>
      <p className={styles.basis}>One desk adjuster’s minutes. The ClaimSurge path is a projection, not measured.</p>
      <Button className={mergeClasses(button.pill, button.secondary)} onClick={onReset}>
        Use the starting assumptions again
      </Button>
    </section>
  );
}
