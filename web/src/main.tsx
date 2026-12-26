import { FluentProvider, makeStyles } from '@fluentui/react-components';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { ClaimsSystemScreen } from './ClaimsSystemScreen';
import { theme } from './theme';

const useStyles = makeStyles({
  // The design's body text, instead of Fluent's 14px.
  root: { fontSize: '15px', lineHeight: '1.55', fontVariantNumeric: 'tabular-nums' },
});

function Root() {
  const styles = useStyles();
  return (
    <FluentProvider theme={theme} className={styles.root}>
      {window.location.pathname === '/claims-system' ? <ClaimsSystemScreen /> : <App />}
    </FluentProvider>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);
