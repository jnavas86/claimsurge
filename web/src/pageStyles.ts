import { makeStyles } from '@fluentui/react-components';
import { color, PHONE } from './theme';

export const usePageStyles = makeStyles({
  // Two columns on a wide screen. On a narrow one the second column moves below the first.
  page: {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'flex-start',
    gap: '64px',
    maxWidth: '1280px',
    marginLeft: 'auto',
    marginRight: 'auto',
    padding: '48px var(--page-side, 48px) 72px',
    [PHONE]: { paddingLeft: '24px', paddingRight: '24px' },
  },
  // The policyholder reads on a phone, so this view is one column the width of a phone, with a phone's margins.
  phone: { maxWidth: '390px', boxSizing: 'border-box', paddingLeft: '24px', paddingRight: '24px' },
  main: { flex: '999 1 600px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '10px' },
  side: { flex: '1 1 360px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '8px' },
  title: { fontSize: '40px', fontWeight: 500, letterSpacing: '-0.025em', lineHeight: '1.1' },
  section: { fontSize: '20px', fontWeight: 500, letterSpacing: '-0.01em' },
  empty: { color: color.gray },
});
