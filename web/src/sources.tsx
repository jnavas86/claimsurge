import { makeStyles, mergeClasses } from '@fluentui/react-components';
import type { Case } from './api';
import { moment } from './format';
import { useLinkStyles } from './links';
import { color } from './theme';

/** The places on the decision view a source link can take you to. */
export type Target =
  | 'pictures'
  | 'policy'
  | 'storm'
  | 'estimate'
  | 'messages'
  | 'statement'
  | 'files'
  | 'checklist'
  | 'log'
  | 'decision';
export type Source = { label: string; to?: Target };

const useStyles = makeStyles({
  // The link keeps its 44px to tap, without adding that much space around its one line of text.
  link: { marginTop: '-8px', marginBottom: '-12px', textAlign: 'left' },
  nowhere: { fontSize: '13px', color: color.gray },
});

const count = (number: number, thing: string) => `${number} ${thing}${number === 1 ? '' : 's'}`;

function pictures(found: Case) {
  const aerials = found.pictures.length === 2 ? 'Aerial pair' : count(found.pictures.length, 'aerial picture');
  if (!found.photos.length) return found.pictures.length ? aerials : '';
  return found.pictures.length ? `${aerials} and ${count(found.photos.length, 'photo')}` : count(found.photos.length, 'photo');
}

/** A source the checklist or the assistant names (app/checklist.py, app/assistant_records.py), as its link words it
 * and where the link goes. With nothing there to show, it goes nowhere. */
export function sourceOf(name: string, found: Case): Source {
  switch (name) {
    case 'Checklist':
      return found.checklist && found.status !== 'closed' ? { label: 'What must be true', to: 'checklist' } : { label: name };
    case 'SIU review':
      return { label: 'Claim history', to: 'log' };
    case "Agents' log":
      return { label: 'Claim history', to: 'log' };
    case 'Decisions':
      return found.decisions.length ? { label: 'Your decisions', to: 'log' } : { label: name };
    case 'Advance schedule':
      return { label: 'Standard advance schedule', to: found.payments.length ? 'decision' : undefined };
    case 'Policy record':
      return { label: 'Claims system, policy record', to: 'policy' };
    case 'Storm data':
      return { label: `Storm data, ${found.storm}`, to: 'storm' };
    case 'Pictures':
      return pictures(found) ? { label: pictures(found), to: 'pictures' } : { label: name };
    case 'Repair estimate':
      return found.estimate ? { label: `Repair estimate, ${found.estimate.contractor}`, to: 'estimate' } : { label: name };
    case 'Price list': {
      const lines = found.estimate?.lines ?? [];
      const flagged = lines.filter((line) => line.well_above || line.list_high === null).length;
      if (!lines.length) return { label: name };
      return { label: flagged ? `Estimate check, ${flagged} of ${lines.length} lines` : 'Estimate check', to: 'estimate' };
    }
    case 'Message thread':
      return { label: found.answer ? `Message thread, ${moment(found.answer.at)}` : name, to: 'messages' };
    case "Policyholder's statement":
      return found.statement ? { label: 'Policyholder’s statement', to: 'statement' } : { label: name };
    case 'Uploaded files and statement':
      if (found.uploads.length) return { label: 'Uploaded files', to: 'files' };
      return found.statement ? { label: 'Policyholder’s statement', to: 'statement' } : { label: name };
    default:
      return { label: name };
  }
}

/** The design's source link, under the fact it supports. It shows you the source on this screen. */
export function SourceLink({ source, onShow }: { source: Source; onShow: (to: Target) => void }) {
  const styles = useStyles();
  const link = useLinkStyles();
  const to = source.to;
  if (!to) return <span className={styles.nowhere}>{source.label}</span>;
  return (
    <button type="button" className={mergeClasses(link.source, link.button, styles.link)} onClick={() => onShow(to)}>
      {source.label} →
    </button>
  );
}
