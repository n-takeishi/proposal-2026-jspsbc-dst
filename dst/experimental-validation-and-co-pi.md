# Svan M2による実機検証とインド側Co-PIに関するメモ

作成日：2026年8月12日

## 出発点

インド側代表者Anuj K. Tiwariから、開発手法の実機検証について次のコメントを受けた。

> Regarding implementation - we are getting a robot platform as part of the project with Indian Space Research Organisation (ISRO).  
> It is from an Indian startup xterra robotics - the model Svan M2 https://xterrarobotics.com/svan-m2/  
> We can use this platform for testing some of theory - we expect to have access to low level control.  
> In that regard, I would recommend if we can add Suraj Kumar as Co PI on the Indian side. He is the scientist at ISRO I am collaborating with - he can help with the experimental evaluations as he has extensive experience in testing legged locomotion algorithms.

## コメントから確認できること

ISROとの共同プロジェクトの一環として、インド側はxTerra Robotics製の四脚ロボットSvan M2を導入する予定である。この機体を、本共同研究で構築するハイブリッドKoopmanモデルと制御法の理論検証に利用できる。低レベル制御インタフェースにもアクセスできる見込みであるが、現時点では確定事項ではないため、申請書では「アクセスできる見込み」と記す。

メーカーの[公式製品ページ](https://xterrarobotics.com/svan-m2/)によれば、Svan M2は12の駆動自由度、固有受容センサ、ROS、Raspberry Pi 4Bのオンボード計算機を備え、最高速度は1.0 m/sである。これらは、胴体・脚の状態と接触イベントを記録し、限られた搭載計算資源の下で予測器と制御器の実時間性を調べる本研究に適している。ただし、取得可能な信号、指令可能な変数、制御周期等は、納入される実機の仕様と提供されるAPIを用いて改めて確認する必要がある。

Tiwariは、共同研究中のISRO研究者Suraj Kumarをインド側Co-PIに加えることを提案した。Kumarは脚式移動アルゴリズムの実機試験について豊富な経験を持ち、安全な段階試験、既存法との比較、失敗条件の切り分けに貢献できる。したがって、Tiwariが歩容・接触条件と制御統合を統括し、Kumarが実験計画と実機評価を主導する分担を申請内容へ反映する。

## 申請書への反映方針

日本側の申請内容では、Svan M2の機種名と導入経路を明記し、抽象的だった「インド側で導入する四脚ロボット」を具体的な実験基盤として説明する。低レベル制御へのアクセスは見込みとして書き、研究開始時にインタフェースを確認する工程と、アクセスが制限された場合の代替策も設ける。また、Kumarをインド側Co-PIとして参画予定の実験評価責任者に位置づける。

JSPS申請書の（4）は「相手国側代表者のみ」を記載する欄であるため、Kumarの経歴・業績は同欄には追加しない。一方、インド側提案書`proposal_260802.pdf`には「5. INDIAN CO-PRINCIPAL INVESTIGATOR (CO-PI)」という空欄があるため、正式合意後はそこへKumarの情報を記入する。日印双方で参加者と役割の記載を一致させる。

## 提出前に確認する事項

1. Kumar本人、IIT Madras、ISROおよびDSTの手続上、Kumarが本課題のCo-PIとして参画できることを確認する。
2. インド側提案書のCo-PI欄に必要な氏名表記、職位、部門、所属機関、郵便住所、電話番号、電子メール、生年月日を取得する。様式が求める略歴、専門性および関連業績も受領する。
3. Svan M2の納入予定時期、設置場所、利用責任者、本共同研究による利用可能期間を確認する。
4. 低レベル制御について、状態・センサ信号、関節またはトルク指令、接触情報、時刻同期、制御周期、ログ取得、ROS/API、オンボード計算機への実装権限を確認する。
5. 非常停止、支持具、試験区域、速度・地形を段階的に広げる基準を含む安全手順をKumarと共同で定める。
6. ISRO支援課題の機体とデータを用いる際の機密保持、データ共有、成果公開、知的財産および謝辞の条件を確認する。
7. Kumarが相互訪問にも参加する場合は、現在TiwariとAryan Soniya Dugeを想定している訪問者、人数、回数および予算を日印双方で再調整する。渡航しない場合も、インド国内での実験評価責任者としての役割を明記する。
