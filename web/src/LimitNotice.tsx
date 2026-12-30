import { makeStyles, shorthands } from '@fluentui/react-components';
import { useModelLimit } from './modelLimit';
import { color, PHONE } from './theme';

const useStyles = makeStyles({
  // Lines up with the page under it (pageStyles.ts), and stays a plain line: a status is a dot and words.
  notice: {
    display: 'flex',
    alignItems: 'baseline',
    gap: '10px',
    maxWidth: '1280px',
    marginLeft: 'auto',
    marginRight: 'auto',
    padding: '24px var(--page-side, 48px) 0',
    [PHONE]: { paddingLeft: '24px', paddingRight: '24px' },
  },
  dot: {
    flexShrink: 0,
    width: '10px',
    height: '10px',
    backgroundColor: color.amber,
    ...shorthands.borderRadius('999px'),
  },
});

/** What the day's limit means, in words: the notice on every screen and the adjuster's question box say the same. */
export const stoppedForToday = (limit: string) =>
  `The AI agents have stopped for today: this demo spends at most $${limit} a day on AI models. They start again at midnight UTC.`;

/** Why the agents aren't working, on every screen, once the day's limit on model use is reached. */
export function LimitNotice() {
  const styles = useStyles();
  const limit = useModelLimit();
  // Always there, so a screen reader hears what appears in it. It's announced like a status, without being one, so
  // each screen's own status stays the only one.
  return (
    <div aria-live="polite" aria-atomic="true">
      {limit && (
        <p className={styles.notice}>
          <span className={styles.dot} aria-hidden="true" />
          <span>{stoppedForToday(limit)} Claims already checked, or prepared earlier, can still be opened and decided.</span>
        </p>
      )}
    </div>
  );
}
