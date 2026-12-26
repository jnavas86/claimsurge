import {
  Button,
  createFocusOutlineStyle,
  makeStyles,
  mergeClasses,
  Menu,
  MenuItemRadio,
  MenuList,
  MenuPopover,
  MenuTrigger,
  shorthands,
} from '@fluentui/react-components';
import type { Role } from './api';
import { useButtonStyles } from './buttons';
import { color } from './theme';

const PHONE = '@media (max-width: 600px)';

const useStyles = makeStyles({
  trigger: { display: 'flex', gap: '10px', paddingLeft: '6px', paddingRight: '16px' },
  initials: {
    display: 'flex',
    flexShrink: 0,
    alignItems: 'center',
    justifyContent: 'center',
    width: '32px',
    height: '32px',
    borderRadius: '999px',
    backgroundColor: color.ink,
    color: color.white,
    fontSize: '12px',
    fontWeight: 500,
  },
  // On a phone the pill shows the role without the person's name.
  wide: { [PHONE]: { display: 'none' } },
  narrow: { display: 'none', [PHONE]: { display: 'inline' } },
  popover: {
    backgroundColor: color.soft,
    ...shorthands.borderStyle('none'),
    ...shorthands.borderRadius('20px'),
    ...shorthands.padding('8px'),
    maxWidth: 'none',
    minWidth: '240px',
  },
  list: { gap: '4px' },
  item: {
    minHeight: '48px',
    alignItems: 'center',
    gap: '10px',
    backgroundColor: 'transparent',
    ...shorthands.borderRadius('999px'),
    paddingRight: '16px',
    ':hover': { backgroundColor: color.white },
    ':hover:active': { backgroundColor: color.white },
    ...createFocusOutlineStyle({ style: { outlineRadius: '999px' } }),
  },
  // Fluent lays the icon out in a small box. The initials circle needs its own width.
  icon: { width: '32px', height: '32px' },
  text: { display: 'flex', flexDirection: 'column', fontSize: '13px', lineHeight: '1.45' },
  role: { fontWeight: 500, color: color.ink },
  person: { color: color.gray },
});

const initials = (name: string) => name.split(' ').map((part) => part[0]).join('');
const capitalized = (text: string) => text[0].toUpperCase() + text.slice(1);

export function RoleSwitcher({ roles, current, onSwitch }: { roles: Role[]; current: Role; onSwitch: (id: string) => void }) {
  const styles = useStyles();
  const button = useButtonStyles();
  const circle = (name: string) => (
    <span className={styles.initials} aria-hidden="true">
      {initials(name)}
    </span>
  );

  return (
    <Menu
      positioning="below-end"
      checkedValues={{ role: [current.id] }}
      onCheckedValueChange={(_, data) => onSwitch(data.checkedItems[0])}
    >
      <MenuTrigger disableButtonEnhancement>
        <Button className={mergeClasses(button.pill, button.secondary, styles.trigger)}>
          {circle(current.name)}
          <span className={styles.wide}>
            {current.name}, {current.role}
          </span>
          <span className={styles.narrow}>{capitalized(current.role)}</span>
        </Button>
      </MenuTrigger>
      <MenuPopover className={styles.popover}>
        <MenuList className={styles.list}>
          {roles.map((role) => (
            <MenuItemRadio
              key={role.id}
              name="role"
              value={role.id}
              className={styles.item}
              icon={{ className: styles.icon, children: circle(role.name) }}
            >
              <span className={styles.text}>
                <span className={styles.role}>{capitalized(role.role)}</span>
                <span className={styles.person}>{role.name}</span>
              </span>
            </MenuItemRadio>
          ))}
        </MenuList>
      </MenuPopover>
    </Menu>
  );
}
