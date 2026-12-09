/**
 * Homepage questions. The same plain text is shown on the page and emitted as FAQPage
 * JSON-LD, so answer engines quote exactly what a reader sees. Counts and the licence are
 * passed in from the catalogue and the lock, never typed here.
 */
export interface FaqEntry { question: string; answer: string }

export interface FaqFacts {
  collections: { titleVi: string; titlePali: string; texts: number }[];
  projectLicenseSpdx: string;
}

export function homeFaq(facts: FaqFacts): FaqEntry[] {
  const total = facts.collections.reduce((sum, item) => sum + item.texts, 0);
  const list = facts.collections.map(item => `${item.titleVi} (${item.titlePali})`).join(', ');
  return [
    {
      question: 'Kinh tạng Pāli (Kinh Nikāya) là gì?',
      answer: `Kinh tạng Pāli là tạng Kinh (Sutta Piṭaka) trong Tam tạng Pāli của Phật giáo Nguyên thủy (Theravāda), ghi lại lời dạy của Đức Phật. Kinh tạng gồm năm bộ Nikāya: ${list}. Website này có mục lục ${total.toLocaleString('vi-VN')} mục đọc thuộc năm bộ.`,
    },
    {
      question: 'Có thể nghe kinh Phật trên website không?',
      answer: 'Có. Nhiều bài kinh có bản đọc tiếng Việt, phát ngay trên trang bài kinh và trong mục lục từng bộ. Bài nào có audio sẽ hiện trình phát trên trang bài.',
    },
    {
      question: 'Bản dịch ở đây dựa trên nguồn nào?',
      answer: 'Nguồn chuẩn là bản Pāli Mahāsaṅgīti do SuttaCentral phân phối. Bản tiếng Anh (chủ yếu của Bhikkhu Sujato) và các bản Việt hiện hành (như của Hòa thượng Thích Minh Châu, Bhikkhu Indacanda) được dùng để đối chiếu, ghi đúng dịch giả theo từng bài. Bản Việt mới của dự án được dịch lại từ Pāli.',
    },
    {
      question: 'Đọc song ngữ Pāli–Việt như thế nào?',
      answer: 'Bài đã có bản Việt mới mở ở chế độ Chỉ Việt để đọc liền mạch; chế độ Bốn bản đặt Pāli, English, Việt hiện hành và bản Việt mới cạnh nhau theo từng đoạn, cùng số hiệu SuttaCentral.',
    },
    {
      question: 'Kinh Pháp Cú và Kinh Trung Bộ nằm ở đâu?',
      answer: 'Kinh Trung Bộ (Majjhima Nikāya) có 152 bài, là bộ được ưu tiên biên dịch. Kinh Pháp Cú (Dhammapada) thuộc Kinh Tiểu Bộ (Khuddaka Nikāya), chia theo 26 phẩm.',
    },
    {
      question: 'Website có miễn phí không?',
      answer: `Có. Không cần tài khoản, không quảng cáo. Bản dịch Việt mới của dự án phát hành theo ${facts.projectLicenseSpdx}; các bản tham khảo giữ điều khoản riêng của từng nguồn, xem trang Nguồn & giấy phép.`,
    },
  ];
}

export function faqSchema(entries: FaqEntry[]) {
  return {
    '@type': 'FAQPage',
    mainEntity: entries.map(entry => ({
      '@type': 'Question', name: entry.question,
      acceptedAnswer: { '@type': 'Answer', text: entry.answer },
    })),
  };
}
