# Figures

本文から読み込む図をこのディレクトリに置きます。たとえば、
`figures/overview.pdf` は次のように読み込みます。

```tex
\noindent\begin{minipage}{\linewidth}
  \centering
  \includegraphics[width=.8\linewidth]{figures/overview.pdf}
  \captionof{figure}{図の説明}
\end{minipage}
```

本文は申請項目ごとに固定頁へ分割しているため、浮動体の `figure` 環境は
使用しません。上のように `minipage` と `\captionof` を用いると、画像と
キャプションを一体のまま配置できます。
