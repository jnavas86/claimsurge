export type Role = { id: string; role: string; name: string };

async function call(path: string, init?: RequestInit) {
  const response = await fetch(`/api/${path}`, init);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response;
}

export const getRoles = async (): Promise<Role[]> => (await call('roles')).json();

export const resetDemo = async () => {
  await call('reset', { method: 'POST' });
};
