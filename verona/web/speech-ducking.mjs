export function attachSpeechDucking(desktop, audios, failure) {
  if (!desktop) return {play: (audio) => audio.play(), stop: async (audio) => audio.pause()};
  const wanted = new Set(), approved = new Set(), generations = new Map(), pending = new Map();
  let queue = Promise.resolve();
  const sync = () => {
    const run = () => {
      if (!desktop.speechDucking) throw new Error("Reopen the native head to load Spotify speech ducking.");
      return desktop.speechDucking(wanted.size > 0);
    };
    queue = queue.then(run, run);
    return queue;
  };
  const release = audio => {
    generations.set(audio, (generations.get(audio) || 0) + 1);
    approved.delete(audio);
    if (!wanted.delete(audio)) return queue;
    return sync();
  };
  async function play(audio, signal) {
    if (pending.has(audio)) return pending.get(audio);
    const generation = (generations.get(audio) || 0) + 1;
    generations.set(audio, generation);
    wanted.add(audio);
    const aborted = () => {
      audio.pause();
    };
    signal?.addEventListener("abort", aborted, {once: true});
    const work = (async () => {
      try {
        await sync();
        if (signal?.aborted || generations.get(audio) !== generation) throw new Error("Speech cancelled.");
        approved.add(audio);
        await audio.play();
      } catch (error) {
        await release(audio);
        throw error;
      } finally {
        signal?.removeEventListener("abort", aborted);
        pending.delete(audio);
      }
    })();
    pending.set(audio, work);
    return work;
  }
  for (const audio of audios) {
    const originalPause = audio.pause.bind(audio);
    let interceptedPauses = 0;
    audio.pause = () => {
      originalPause();
      release(audio).catch(failure);
    };
    audio.addEventListener("play", () => {
      if (approved.has(audio) && wanted.has(audio)) return;
      // The preview's native controls bypass our pre-play call. Pause that request,
      // then resume only after the native guardian confirms the Spotify lease.
      interceptedPauses++;
      originalPause();
      play(audio).catch(failure);
    });
    audio.addEventListener("pause", () => {
      if (interceptedPauses) { interceptedPauses--; return; }
      release(audio).catch(failure);
    });
    for (const event of ["ended", "error", "emptied"]) {
      audio.addEventListener(event, () => release(audio).catch(failure));
    }
  }
  desktop.onSpeechDuckingError?.(message => {
    for (const audio of audios) audio.pause();
    failure(new Error(message));
  });
  return {
    play,
    async stop(audio) {
      audio.pause();
      await queue;
    },
  };
}
