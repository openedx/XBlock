import { type MessageFormatElement } from "react-intl";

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
  locale?: string;
  messages?: Record<string, string> | Record<string, MessageFormatElement[]>;
}
