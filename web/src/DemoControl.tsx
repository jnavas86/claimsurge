import { Button, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { getSampleAnswers, type SampleAnswers } from './api';
import { useButtonStyles } from './buttons';
import { WorkingDot } from './labels';
import { usePageStyles } from './pageStyles';
import { playSampleAnswers, useSampleAnswers } from './sampleAnswers';
import { ScreenError } from './states';
import { color } from './theme';
import { useLoad } from './useLoad';

const useStyles = makeStyles({
  section: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '16px' },
  gray: { color: color.gray, maxWidth: '640px' },
  working: { display: 'flex', alignItems: 'center', gap: '10px', color: color.gray },
  note: { fontSize: '13px', color: color.gray },
  block: { width: 'min(240px, 100%)', height: '44px', ...shorthands.borderRadius('999px') },
});

/** For the demo only: plays the other sample policyholders' answers, so the adjuster's queue fills. */
export function DemoControl({ cases }: { cases: number }) {
  const styles = useStyles();
  const page = usePageStyles();
  const run = useSampleAnswers();
  // Read again after each claim, and when loading the storm opens the cases.
  const { data, failed, retry } = useLoad(getSampleAnswers, '', `${cases} ${run.done} ${run.running}`);

  return (
    <section className={styles.section} aria-label="Demo control">
      <h2 className={page.section}>Demo control</h2>
      <p className={styles.gray}>
        The other sample policyholders don’t answer on their own. This plays their made-up answers with their sample
        photos, marks each as a simulated answer, and runs the whole agent team on every claim. Marisol Vega and Lucia
        Ibarra can answer for themselves, each in the policyholder’s view. If Lucia hasn’t, this plays her answer too.
      </p>
      {failed ? (
        <ScreenError message="The demo control couldn’t be read." onRetry={retry} />
      ) : !data ? (
        <Skeleton aria-label="Loading">
          <SkeletonItem className={styles.block} />
        </Skeleton>
      ) : !data.connected ? (
        <p className={page.empty}>
          The agents aren’t connected here, so the sample claims can’t be checked. The README says how to connect them.
        </p>
      ) : !data.cases ? (
        <p className={page.empty}>Load the storm first.</p>
      ) : (
        <Controls data={data} />
      )}
    </section>
  );
}

function Controls({ data }: { data: SampleAnswers }) {
  const styles = useStyles();
  const button = useButtonStyles();
  const run = useSampleAnswers();
  const left = data.to_do === 1 ? 'the claim left' : `the ${data.to_do} claims left`;

  return (
    <>
      {data.limit_reached ? (
        <p>
          The agents have reached today’s limit on model use, so nothing more can be played until midnight UTC.
        </p>
      ) : (
        (run.running || data.to_do > 0) && (
          <Button
            className={mergeClasses(button.pill, button.secondary)}
            onClick={() => playSampleAnswers(data.to_do)}
            disabledFocusable={run.running}
          >
            {run.running ? 'Playing the sample answers…' : data.to_play ? 'Play the sample answers' : `Check ${left}`}
          </Button>
        )
      )}
      {run.running ? (
        <p className={styles.working} role="status">
          <WorkingDot />
          Claim {Math.min(run.done + 1, run.total)} of {run.total}.{run.latest && ` Last done: ${run.latest}.`}
        </p>
      ) : (
        !data.to_do && <p role="status">All the sample answers are in.</p>
      )}
      {!run.running && !data.limit_reached && run.failed > 0 && (
        <p role="alert">
          The evidence agent gave no answer for {run.failed} {run.failed === 1 ? 'claim' : 'claims'}. Try again.
        </p>
      )}
      {!run.running && !data.limit_reached && run.error && <p role="alert">That didn’t work. Try again.</p>}
      {data.checked > 0 && (
        <p className={styles.note}>
          {data.checked} {data.checked === 1 ? 'claim' : 'claims'} checked, ${data.cost_usd.toFixed(3)} of model use.
          {data.not_reached === 1 && ' 1 sample policyholder hasn’t been reached, so nothing is played for them.'}
          {data.not_reached > 1 &&
            ` ${data.not_reached} sample policyholders haven’t been reached, so nothing is played for them.`}
        </p>
      )}
    </>
  );
}
