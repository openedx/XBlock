export interface XBlockRuntime {
  handlerUrl: (element: Element | null, action: string) => string;
  notify: (action: string, data: object) => void;
}

export interface ThemeConfig {
  version: number;
  core?: {
    url: string;
  };
  defaults?: {
    light?: string;
    dark?: string;
  };
  variants?: {
    [key: string]: {
      url: string;
    };
  };
}

export interface XBlockConfig {
  theme?: ThemeConfig | null;
}

export interface SaveStudioBlockParams<T = unknown> {
  saveUrl: string;
  data: T;
  runtime: XBlockRuntime;
  errorMessage?: string | ((response: unknown) => string);
}
