/** @jsx h */
declare namespace JSX { interface IntrinsicElements { [name: string]: unknown } }
declare function h(...args: unknown[]): unknown;
declare function t(key: string): string;
declare function signOut(url: string): void;
const settings = <section>
<button onClick={() => signOut("/auth/signout")}>{t("logout")}</button>
<blockquote>{t("quote")}</blockquote>
<button aria-label="削除">削除</button>
</section>;
