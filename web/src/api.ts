export type Role = { id: string; role: string; name: string };

// The records of the stand-in claims system, as the connector returns them.
export type Policy = {
  policy_id: string;
  holder: string;
  address: string;
  town: string;
  status: string;
  coverage_a_dwelling: number;
};
export type Decision = { id: string; outcome: string; amount: number; decided_by: string; decided_at: string };
export type PaymentRequest = { id: string; amount: number; requested_at: string };
export type Claim = {
  claim_id: string;
  policy_id: string;
  loss_date: string;
  filed_at: string;
  decisions: Decision[];
  payment_requests: PaymentRequest[];
};

async function call(path: string, init?: RequestInit) {
  const response = await fetch(`/api/${path}`, init);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response;
}

export const getRoles = async (): Promise<Role[]> => (await call('roles')).json();

export const getPolicies = async (): Promise<Policy[]> => (await call('claims-system/policies')).json();

export const getClaims = async (): Promise<Claim[]> => (await call('claims-system/claims')).json();

export const resetDemo = async () => {
  await call('reset', { method: 'POST' });
};
