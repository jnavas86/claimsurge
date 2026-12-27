import { Refused } from './api';
import { ScreenError } from './states';

/** A refusal shows the app's sentence, with nothing to try again. Anything else is a failure to read. */
export function LoadFailure({ error, message, onRetry }: { error: unknown; message: string; onRetry: () => void }) {
  if (error instanceof Refused) return <p role="alert">{error.message}</p>;
  return <ScreenError message={message} onRetry={onRetry} />;
}
