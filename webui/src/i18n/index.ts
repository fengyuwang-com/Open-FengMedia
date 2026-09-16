import type { Request, Response, NextFunction } from 'express';
import { zh, Dict } from './zh';
import { en } from './en';

export type Lang = 'zh' | 'en';

const COOKIE = 'fm_lang';
const ONE_YEAR = 365 * 24 * 60 * 60; // 秒

const DICTS: Record<Lang, Dict> = { zh, en };

function isLang(v: unknown): v is Lang {
  return v === 'zh' || v === 'en';
}

/** 按语言取词典 */
export function getDict(lang: Lang): Dict {
  return DICTS[lang] || zh;
}

/** 从 cookie 解析当前语言（默认 zh） */
export function parseLang(cookieHeader: string | undefined): Lang {
  if (!cookieHeader) return 'zh';
  const m = cookieHeader.match(new RegExp('(?:^|;\\s*)' + COOKIE + '=(zh|en)'));
  return m ? (m[1] as Lang) : 'zh';
}

/** 按点路径取词条，{n} / {name} 等占位符用 params 替换 */
export function makeT(dict: Dict): (path: string, params?: Record<string, string | number>) => string {
  return function t(path: string, params?: Record<string, string | number>): string {
    let cur: unknown = dict;
    for (const seg of path.split('.')) {
      if (cur && typeof cur === 'object' && seg in (cur as Record<string, unknown>)) {
        cur = (cur as Record<string, unknown>)[seg];
      } else {
        return path; // 查不到返回 key 本身，便于发现问题
      }
    }
    let s = typeof cur === 'string' ? cur : path;
    if (params) {
      for (const k of Object.keys(params)) {
        s = s.split('{' + k + '}').join(String(params[k]));
      }
    }
    return s;
  };
}

/** locale 中间件：?lang=en 切换并种一年 cookie；注入 res.locals.lang / res.locals.t */
export function i18nMiddleware(req: Request, res: Response, next: NextFunction): void {
  const urlLang = req.query.lang;
  let lang = parseLang(req.headers.cookie);

  if (isLang(urlLang)) {
    lang = urlLang;
    res.setHeader('Set-Cookie', `${COOKIE}=${lang}; Path=/; Max-Age=${ONE_YEAR}; SameSite=Lax`);
  }

  res.locals.lang = lang;
  res.locals.t = makeT(getDict(lang));
  next();
}
