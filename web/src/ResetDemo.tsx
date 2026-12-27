import { Button, makeStyles, mergeClasses } from '@fluentui/react-components';
import { useEffect, useState } from 'react';
import { resetDemo } from './api';
import { useButtonStyles } from './buttons';
import { forgetSampleAnswers } from './sampleAnswers';
import { color } from './theme';

const useStyles = makeStyles({
  reset: { position: 'relative' },
  // Sits under the button, so the message never pushes the header around.
  notice: { position: 'absolute', top: '100%', left: 0, whiteSpace: 'nowrap', color: color.gray },
  failed: { color: color.ink },
});

export function ResetDemo({ onReset }: { onReset: () => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  const [result, setResult] = useState<'done' | 'failed'>();

  useEffect(() => {
    if (!result) return;
    const timer = setTimeout(() => setResult(undefined), 5000);
    return () => clearTimeout(timer);
  }, [result]);

  async function reset() {
    setResult(undefined);
    forgetSampleAnswers(); // the demo control stops before the data it works on goes
    try {
      await resetDemo();
      onReset();
      setResult('done');
    } catch {
      setResult('failed');
    }
  }

  return (
    <div className={styles.reset}>
      <Button className={mergeClasses(button.pill, button.secondary)} onClick={reset}>
        Reset demo
      </Button>
      <span role="status" className={mergeClasses(styles.notice, result === 'failed' && styles.failed)}>
        {result === 'done' && 'Demo reset.'}
        {result === 'failed' && 'The reset didn’t work. Try again.'}
      </span>
    </div>
  );
}
