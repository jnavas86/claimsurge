import { Button, Field, Input, makeStyles, mergeClasses, shorthands, Textarea } from '@fluentui/react-components';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { decide, Refused, type Case, type Payment, type PaymentKind } from './api';
import { useButtonStyles } from './buttons';
import { money } from './format';
import { color } from './theme';

// Each payment's words, in a sentence.
export const PAYMENT_WORDS: Record<PaymentKind, string> = {
  advance: 'living-expense advance',
  repair: 'repair payment',
  limit: 'policy limit',
  coverage: 'coverage question',
};

const useStyles = makeStyles({
  buttons: { display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center', width: 'fit-content' },
  form: { display: 'flex', flexDirection: 'column', gap: '16px', maxWidth: '480px' },
  // White on the soft panel, with no border around it. The focus ring is the design's, in ink.
  field: {
    backgroundColor: color.white,
    ...shorthands.borderRadius('16px'),
    '::after': { display: 'none' },
    ':focus-within': { outlineStyle: 'solid', outlineWidth: '2px', outlineColor: color.ink, outlineOffset: '2px' },
  },
  amount: { minHeight: '48px', alignSelf: 'flex-start', width: 'min(240px, 100%)' },
});

type Mode = 'choose' | 'change' | 'send_back';

/** The design's three actions: approve is the one black button, and changing the amount or sending it back open a
 * short form whose own button is then the black one. `changeOnly` leaves approving out, after the SIU confirmed a
 * finding on the estimate: changing the amount is then the black one. */
export function DecisionActions({
  found,
  payment,
  changeOnly,
  onDecided,
  onRefused,
}: {
  found: Case;
  payment: Payment;
  changeOnly?: boolean;
  onDecided: (said: string, sentBack: boolean) => Promise<void>;
  onRefused: (why: string) => void; // an empty one clears the last
}) {
  const styles = useStyles();
  const button = useButtonStyles();
  const [mode, setMode] = useState<Mode>('choose');
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const changeButton = useRef<HTMLButtonElement>(null);
  const sendBackButton = useRef<HTMLButtonElement>(null);
  const cancelled = useRef<Mode>(undefined);
  const words = PAYMENT_WORDS[payment.kind];
  // What the policy covers caps a changed amount: living expenses for an advance, the home for the rest.
  const cover = payment.kind === 'advance' ? found.policy.coverage_d_living_expense : found.policy.coverage_a_dwelling;

  // After Cancel, the keyboard goes back to the button that opened the form.
  useEffect(() => {
    if (mode !== 'choose' || !cancelled.current) return;
    (cancelled.current === 'change' ? changeButton : sendBackButton).current?.focus();
    cancelled.current = undefined;
  }, [mode]);

  async function send(action: 'approve' | 'change' | 'send_back', value: number | null, said: string) {
    setBusy(true);
    onRefused('');
    try {
      await decide(found.case_id, { kind: payment.kind, action, amount: value, reason: action === 'approve' ? '' : reason });
      await onDecided(said, action === 'send_back');
      setMode('choose');
    } catch (error) {
      onRefused(error instanceof Refused ? error.message : 'The decision couldn’t be saved. Try again.');
    }
    setBusy(false);
  }

  function approve(value: number) {
    const said = value
      ? `You approved the ${money(value)} ${words}. The payment is requested in the claims system.`
      : 'You approved it. Nothing is paid, as it’s below the deductible.';
    send('approve', value, said);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (mode === 'change') {
      const value = Number(amount);
      send('change', value, `You approved ${money(value)} for the ${words}. The payment is requested in the claims system.`);
    } else {
      send('send_back', null, `You sent back the ${words}.`);
    }
  }

  function open(next: Mode) {
    onRefused('');
    setReason('');
    setMode(next);
  }

  function cancel() {
    cancelled.current = mode;
    onRefused('');
    setMode('choose');
  }

  const primary = mergeClasses(button.pill, button.primary);
  const other = mergeClasses(button.pill, button.onPanel);

  return (
    <>
      {mode === 'choose' ? (
        <div className={styles.buttons} data-tour="actions">
          {payment.state === 'unpaid' ? (
            <Button className={primary} disabledFocusable={busy} onClick={() => approve(payment.amount!)}>
              {busy ? 'Saving…' : `Request the ${money(payment.amount!)} payment`}
            </Button>
          ) : (
            <>
              {payment.amount !== null && !changeOnly && (
                <Button className={primary} disabledFocusable={busy} onClick={() => approve(payment.amount!)}>
                  {busy ? 'Saving…' : `Approve ${money(payment.amount)}`}
                </Button>
              )}
              {payment.amount !== null && (
                <Button className={changeOnly ? primary : other} ref={changeButton} onClick={() => open('change')}>
                  Change amount
                </Button>
              )}
              {/* With no amount to approve, sending back is the one action. */}
              <Button
                className={payment.amount === null ? primary : other}
                ref={sendBackButton}
                onClick={() => open('send_back')}
              >
                Send back
              </Button>
            </>
          )}
        </div>
      ) : (
        <form className={styles.form} onSubmit={submit} aria-label={mode === 'change' ? 'Change amount' : 'Send back'}
          data-tour="actions">
          {mode === 'change' && (
            <Field label="New amount" hint={`No more than ${money(cover)}, the policy’s cover for it.`}>
              <Input
                autoFocus
                required
                type="number"
                inputMode="decimal"
                min={0.01}
                max={cover}
                step={0.01}
                contentBefore="$"
                appearance="filled-lighter"
                className={mergeClasses(styles.field, styles.amount)}
                value={amount}
                onChange={(_, data) => setAmount(data.value)}
              />
            </Field>
          )}
          <Field label={mode === 'change' ? 'Why are you changing it?' : 'What needs to happen before you decide?'}>
            <Textarea
              autoFocus={mode === 'send_back'}
              required
              maxLength={500}
              rows={3}
              resize="vertical"
              appearance="filled-lighter"
              className={styles.field}
              value={reason}
              onChange={(_, data) => setReason(data.value)}
            />
          </Field>
          <div className={styles.buttons}>
            <Button type="submit" className={primary} disabledFocusable={busy}>
              {busy ? 'Saving…' : mode === 'send_back' ? 'Send back' : amount ? `Approve ${money(Number(amount))}` : 'Approve new amount'}
            </Button>
            <Button className={other} onClick={cancel}>
              Cancel
            </Button>
          </div>
        </form>
      )}
    </>
  );
}
