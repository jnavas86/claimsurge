import { call, type Picture } from './api';

export type Message = {
  from: 'assistant' | 'policyholder';
  at: string;
  paragraphs: string[];
  // On the assistant's messages: how to reach a person.
  reach?: string;
  phone?: string;
  link?: string; // the case the message asks you to open
};
export type SamplePhoto = { name: string; label: string; url: string };
export type MyCase = {
  case_id: string;
  policy_id: string;
  address: string;
  town: string;
  messages: Message[];
  answer: { damaged: boolean; livable: boolean | null; photos: { name: string; label: string }[] } | null;
  pictures: Picture[];
  sample_photos: SamplePhoto[];
};
export type NewAnswer = { damaged: boolean; livable: boolean | null; photos: string[] };

/** The policyholder's case, or none before the storm has reached their home. */
export const getMyCase = async (): Promise<{ case: MyCase | null }> => (await call('policyholder')).json();

export const sendAnswer = async (answer: NewAnswer): Promise<MyCase> => {
  const sent = await call('policyholder/answer', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(answer),
  });
  return (await sent.json()).case;
};
