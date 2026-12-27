import { Button, makeStyles, mergeClasses, shorthands, Skeleton, SkeletonItem } from '@fluentui/react-components';
import { useButtonStyles } from './buttons';
import { usePageStyles } from './pageStyles';

const useStyles = makeStyles({
  // Soft gray blocks in the shape of the content they stand for.
  pill: { width: '220px', height: '44px', ...shorthands.borderRadius('999px') },
  title: { width: 'min(260px, 100%)', height: '44px', ...shorthands.borderRadius('16px') },
  line: { width: 'min(420px, 100%)', height: '23px', ...shorthands.borderRadius('999px') },
  side: { width: 'min(240px, 100%)', height: '31px', ...shorthands.borderRadius('16px') },
  error: { alignItems: 'flex-start', gap: '24px' },
  screenError: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '24px' },
});

/** One sentence on what went wrong, and one action to fix it. */
export function ScreenError({ message, onRetry }: { message: string; onRetry: () => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  return (
    <div className={styles.screenError} role="alert">
      <p>{message}</p>
      <Button className={mergeClasses(button.pill, button.primary)} onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

export function LoadingPill() {
  const styles = useStyles();
  return (
    <Skeleton aria-hidden="true">
      <SkeletonItem className={styles.pill} />
    </Skeleton>
  );
}

export function LoadingPage() {
  const styles = useStyles();
  const page = usePageStyles();
  return (
    <main className={page.page} aria-busy="true" aria-label="Loading">
      <Skeleton className={page.main}>
        <SkeletonItem className={styles.title} />
        <SkeletonItem className={styles.line} />
      </Skeleton>
      <Skeleton className={page.side}>
        <SkeletonItem className={styles.side} />
        <SkeletonItem className={styles.line} />
      </Skeleton>
    </main>
  );
}

export function LoadError() {
  const styles = useStyles();
  const page = usePageStyles();
  const button = useButtonStyles();
  return (
    <main className={page.page}>
      <div className={mergeClasses(page.main, styles.error)} role="alert">
        <p>ClaimSurge couldn’t load.</p>
        {/* Reloading also signs you in again, if the session ran out. */}
        <Button className={mergeClasses(button.pill, button.primary)} onClick={() => window.location.reload()}>
          Reload the page
        </Button>
      </div>
    </main>
  );
}
