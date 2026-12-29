import { call, type Picture } from './api';

export type Message = {
  from: 'assistant' | 'policyholder';
  at: string;
  paragraphs: string[];
  // On the assistant's messages: how to reach a person.
  reach?: string;
  phone?: string;
  link?: string; // the case the message asks you to open
  asks_for?: string; // on a message asking the policyholder for something
  // On the policyholder's own: a short note they added, or that they have no photo of why they can't live there.
  note?: string;
  no_photo?: boolean;
};
export type SamplePhoto = { name: string; label: string; url: string };
export type MyCase = {
  case_id: string;
  policy_id: string;
  address: string;
  town: string;
  messages: (Message & { photos?: SamplePhoto[] })[]; // photos: the ones the policyholder added with it
  answer: { damaged: boolean; livable: boolean | null; photos: { name: string; label: string }[] } | null;
  pictures: Picture[];
  sample_photos: SamplePhoto[];
  // What's been asked for and not yet answered, with the photos not sent yet.
  request: { text: string; photos: SamplePhoto[]; for_photos: boolean } | null;
  // What they can add to a filed claim at any time. no_photo: a photo of why they can't live there was asked for,
  // and they can say they have none.
  add: { photos: SamplePhoto[]; no_photo: boolean } | null;
  working: boolean; // the agents are working on the claim
};
export type NewAnswer = { damaged: boolean; livable: boolean | null; photos: string[] };
export type Addition = { photos: string[]; note: string; no_photo: boolean };

/** The policyholder's case, or none before the storm has reached their home. */
export const getMyCase = async (): Promise<{ case: MyCase | null }> => (await call('policyholder')).json();

/** Whether the agents are still working, asked while the phone waits. */
export const getWorking = async (): Promise<boolean> => (await (await call('policyholder/working')).json()).working;

export const sendAnswer = (answer: NewAnswer): Promise<MyCase> => send('policyholder/answer', answer);

export const addToClaim = (addition: Addition): Promise<MyCase> => send('policyholder/photos', addition);

async function send(path: string, body: object): Promise<MyCase> {
  const sent = await call(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  return (await sent.json()).case;
}
