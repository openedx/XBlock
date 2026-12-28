const defaultArgs = () => ({
  contentType: "application/json",
  method: "POST",
});

export type StudioCallAjaxSettings<T> = Partial<Omit<JQueryAjaxSettings, "data">> & { data: T };
type NormalizedJQueryAjaxSettings<T> = Omit<StudioCallAjaxSettings<T>, "data"> & {
  data: T | string;
};

/**
 Helper that wraps JQuery's AJAX in a promise so you can use it like modern JavaScript. For convenience
 with use alongside XBlocks, assumes the method is post and the content type is application/json.
 */
export const callServer = <T, C = unknown>(args: StudioCallAjaxSettings<C>): Promise<T> => {
  const resolvedSettings: NormalizedJQueryAjaxSettings<C> = {
    ...defaultArgs(),
    ...args,
  };
  if (
    typeof resolvedSettings.data === "object" &&
    // typeof null is 'object', believe it or not.
    resolvedSettings.data !== null &&
    resolvedSettings.contentType === "application/json"
  ) {
    resolvedSettings.data = JSON.stringify(resolvedSettings.data);
  }

  return new Promise<T>((resolve, reject) => {
    void $.ajax(resolvedSettings as JQueryAjaxSettings)
      .done(resolve)
      .fail(reject);
  });
};
