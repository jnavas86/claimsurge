import { makeStyles, mergeClasses, shorthands } from '@fluentui/react-components';
import type { ReactNode } from 'react';
import { messageTime } from './format';
import type { Message } from './policyholderApi';
import { color } from './theme';

const useStyles = makeStyles({
  item: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '8px' },
  ownItem: { alignItems: 'flex-end' },
  when: { fontSize: '13px', color: color.gray },
  // The design's messages: the assistant's in soft gray at the left, the person's in black at the right.
  bubble: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-start',
    gap: '10px',
    maxWidth: '300px',
    padding: '14px 16px',
    fontSize: '14px',
    ...shorthands.borderRadius('20px'),
  },
  theirs: { backgroundColor: color.soft },
  own: { backgroundColor: color.ink, color: color.white },
});

/** A message under who sent it and when. `footer` goes inside it, `children` under it. */
export function Bubble({
  message,
  from,
  footer,
  children,
}: {
  message: Message;
  from: string;
  footer?: ReactNode;
  children?: ReactNode;
}) {
  const styles = useStyles();
  const own = message.from === 'policyholder';
  return (
    <li className={mergeClasses(styles.item, own && styles.ownItem)}>
      <span className={styles.when}>
        {from}, {messageTime(message.at)}
      </span>
      <div className={mergeClasses(styles.bubble, own ? styles.own : styles.theirs)}>
        {message.paragraphs.map((paragraph) => (
          <p key={paragraph}>{paragraph}</p>
        ))}
        {footer}
      </div>
      {children}
    </li>
  );
}
