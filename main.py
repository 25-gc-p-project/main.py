"""
네이버 스마트스토어 크롤러 (undetected-chromedriver 버전)
봇 탐지 우회 전문 라이브러리 사용
"""
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import requests
import json
import csv
import re
import time
import random
from typing import Optional, List
from datetime import datetime


def random_delay(min_sec=1.0, max_sec=3.0):
    """랜덤 딜레이"""
    delay = random.uniform(min_sec, max_sec)
    print(f"[*] {delay:.1f}초 대기...")
    time.sleep(delay)


def extract_preloaded_state(html: str) -> Optional[dict]:
    """HTML에서 __PRELOADED_STATE__ JSON 추출"""
    pattern = r'window\.__PRELOADED_STATE__\s*=\s*({.*?});?\s*</script>'
    match = re.search(pattern, html, re.DOTALL)
    
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    
    pattern2 = r'__PRELOADED_STATE__\s*=\s*(\{.+?\})\s*;?\s*window\.'
    match2 = re.search(pattern2, html, re.DOTALL)
    
    if match2:
        try:
            return json.loads(match2.group(1))
        except json.JSONDecodeError:
            pass
    
    return None


def parse_product_info(data: dict) -> dict:
    """상품 정보 파싱"""
    result = {}
    
    # payReferenceKey 추출 (smartStoreV2.channel.payReferenceKey)
    smart_store = data.get("smartStoreV2", {})
    channel = smart_store.get("channel", {})
    result["payReferenceKey"] = channel.get("payReferenceKey", "")
    
    # productNo 추출 (simpleProductForDetailPage.A.productNo)
    simple_product = data.get("simpleProductForDetailPage", {}).get("A", {})
    result["productNo"] = simple_product.get("productNo", "")
    
    # 상품명
    result["name"] = simple_product.get("name", "")
    
    # 가격 정보
    result["price"] = simple_product.get("salePrice", 0)
    result["original_price"] = simple_product.get("originalPrice", 0)
    result["discount_rate"] = simple_product.get("discountRate", 0)
    
    # 판매자 정보
    product_channel = simple_product.get("channel", {})
    result["seller"] = product_channel.get("channelName", "")
    result["channelNo"] = product_channel.get("channelNo", "")
    
    # 리뷰 정보
    review_amount = simple_product.get("reviewAmount", {})
    result["review_count"] = review_amount.get("totalReviewCount", 0)
    result["rating"] = review_amount.get("averageReviewScore", 0)
    
    # 이미지
    images = simple_product.get("representativeImageUrls", [])
    if not images:
        images = simple_product.get("productImages", [])
    result["images"] = images
    
    return result


def human_like_scroll(driver):
    """사람처럼 스크롤"""
    for _ in range(random.randint(2, 4)):
        scroll_amount = random.randint(200, 500)
        driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
        time.sleep(random.uniform(0.3, 0.8))


def fetch_reviews(pay_reference_key: str, product_no: int, page: int = 1, page_size: int = 20) -> Optional[dict]:
    """
    리뷰 API 호출
    
    Args:
        pay_reference_key: checkoutMerchantNo로 사용
        product_no: originProductNo로 사용
        page: 페이지 번호 (1부터 시작)
        page_size: 한 페이지당 리뷰 수 (기본 20)
    
    Returns:
        리뷰 데이터 dict 또는 None
    """
    url = "https://m.shopping.naver.com/popup/api/v1/contents/reviews/query-pages"
    
    headers = {
        "accept": "application/json, text/plain, */*",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": "ko,en-US;q=0.9,en;q=0.8,ru;q=0.7",
        "cache-control": "no-cache",
        "content-type": "application/json",
        "origin": "https://m.shopping.naver.com",
        "pragma": "no-cache",
        "priority": "u=1, i",
        "sec-ch-ua": '"Chromium";v="140", "Whale";v="4", "Not.A/Brand";v="99"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Whale/4.34.340.19 Safari/537.36",
        "x-client-version": "20251204115301"
    }
    
    payload = {
        "checkoutMerchantNo": int(pay_reference_key),
        "originProductNo": int(product_no),
        "page": page,
        "pageSize": page_size,
        "reviewSearchSortType": "REVIEW_RANKING"
    }
    
    try:
        print(f"[*] 리뷰 API 호출 (page={page})...")
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        
        print(f"    Status: {response.status_code}")
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"[ERROR] {response.text[:500]}")
            return None
            
    except Exception as e:
        print(f"[ERROR] {e}")
        return None


def save_reviews_to_csv(reviews: List[dict], filename: str = "reviews.csv"):
    """
    리뷰 데이터를 CSV 파일로 저장
    
    Args:
        reviews: 리뷰 리스트
        filename: 저장할 파일명
    """
    if not reviews:
        print("[!] 저장할 리뷰가 없습니다.")
        return
    
    # CSV 컬럼 정의
    fieldnames = [
        "리뷰ID",
        "작성자",
        "평점",
        "리뷰타입",
        "컨텐츠타입",
        "작성일",
        "도움수",
        "상품명",
        "옵션",
        "리뷰내용",
        "이미지수",
        "동영상수",
        "이미지URL",
    ]
    
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for review in reviews:
            # 첨부파일 분류
            attaches = review.get("reviewAttaches", [])
            images = [a for a in attaches if a.get("reviewAttachmentType") == "I"]
            videos = [a for a in attaches if a.get("reviewAttachmentType") == "M"]
            
            # 이미지 URL 리스트
            image_urls = [img.get("attachUrl", "") for img in images]
            
            # 작성일 포맷 변환
            create_date = review.get("createDate", "")
            if create_date:
                try:
                    dt = datetime.fromisoformat(create_date.replace("+00:00", ""))
                    create_date = dt.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    pass
            
            row = {
                "리뷰ID": review.get("id", ""),
                "작성자": review.get("maskedWriterId", ""),
                "평점": review.get("reviewScore", ""),
                "리뷰타입": review.get("reviewType", ""),
                "컨텐츠타입": review.get("reviewContentClassType", ""),
                "작성일": create_date,
                "도움수": review.get("helpCount", 0),
                "상품명": review.get("productName", ""),
                "옵션": review.get("productOptionContent", ""),
                "리뷰내용": review.get("reviewContent", "").replace("\n", " "),
                "이미지수": len(images),
                "동영상수": len(videos),
                "이미지URL": " | ".join(image_urls),
            }
            
            writer.writerow(row)
    
    print(f"[*] CSV 저장 완료: {filename} ({len(reviews)}개 리뷰)")


def fetch_all_reviews(pay_reference_key: str, product_no: int, max_pages: int = 10) -> List[dict]:
    """
    모든 리뷰 수집 (페이지네이션)
    
    Args:
        pay_reference_key: checkoutMerchantNo
        product_no: originProductNo
        max_pages: 최대 수집 페이지 수
    
    Returns:
        리뷰 리스트
    """
    all_reviews = []
    total_elements = 0
    
    for page in range(1, max_pages + 1):
        result = fetch_reviews(pay_reference_key, product_no, page=page)
        
        if not result:
            break
        
        reviews = result.get("contents", [])
        if not reviews:
            print(f"[*] 더 이상 리뷰가 없습니다. (page={page})")
            break
        
        all_reviews.extend(reviews)
        total_elements = result.get("totalElements", 0)
        print(f"    수집된 리뷰: {len(reviews)}개 (총 {len(all_reviews)}/{total_elements}개)")
        
        # 마지막 페이지 확인
        is_last = result.get("last", False)
        total_pages = result.get("totalPages", 1)
        
        if is_last or page >= total_pages:
            print(f"[*] 마지막 페이지 도달 (page={page}/{total_pages})")
            break
        
        # 다음 페이지 전 딜레이
        random_delay(0.5, 1.5)
    
    return all_reviews


def get_product_info(url: str) -> Optional[dict]:
    """
    undetected-chromedriver를 사용한 상품 정보 크롤링
    """
    # URL을 데스크탑 버전으로 변환
    if url.startswith("https://m."):
        url = url.replace("https://m.smartstore.naver.com", "https://smartstore.naver.com")
    if "brand.naver.com" in url:
        url = url.replace("https://brand.naver.com", "https://smartstore.naver.com")
    
    print("[*] 브라우저 시작...")
    
    # Chrome 옵션 설정
    options = uc.ChromeOptions()
    options.add_argument("--lang=ko-KR")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--window-size=1920,1080")
    
    driver = None
    
    try:
        # undetected-chromedriver 시작 (Chrome 버전 142)
        driver = uc.Chrome(options=options, version_main=142)
        driver.set_page_load_timeout(30)
        
        # 1단계: 네이버 메인 방문
        print("[1] 네이버 메인 방문...")
        driver.get("https://www.naver.com")
        random_delay(2.0, 4.0)
        
        # 2단계: 상품 페이지 접근
        print(f"[2] 상품 페이지 접근: {url}")
        driver.get(url)
        
        # 페이지 로딩 대기
        random_delay(3.0, 5.0)
        
        # 캡챠 확인
        if "captcha" in driver.page_source.lower() or "보안문자" in driver.page_source:
            print("[!] 캡챠 감지됨! 수동으로 해결해주세요...")
            print("[*] 30초 대기 중...")
            time.sleep(30)
        
        # 사람처럼 스크롤
        print("[*] 페이지 스크롤...")
        human_like_scroll(driver)
        
        # HTML 가져오기
        html = driver.page_source
        print(f"[*] HTML 길이: {len(html)}")
        
        # __PRELOADED_STATE__ 추출
        state = extract_preloaded_state(html)
        
        if state:
            print("[*] __PRELOADED_STATE__ 발견!")
            product_info = parse_product_info(state)
            product_info["raw_state"] = state
            return product_info
        
        # JavaScript로 직접 추출 시도
        print("[*] JavaScript로 추출 시도...")
        try:
            state_js = driver.execute_script("return window.__PRELOADED_STATE__")
            if state_js:
                print("[*] JavaScript에서 __PRELOADED_STATE__ 발견!")
                product_info = parse_product_info(state_js)
                product_info["raw_state"] = state_js
                return product_info
        except Exception as e:
            print(f"[!] JS 추출 실패: {e}")
        
        # DOM에서 직접 추출
        print("[*] DOM에서 직접 추출...")
        try:
            product_info = {}
            
            # 상품명 추출 시도
            selectors = [
                "h3._3oDjX",
                "[class*='ProductName']",
                "[class*='product-name']",
                "h1",
                "h2",
            ]
            
            for selector in selectors:
                try:
                    el = driver.find_element(By.CSS_SELECTOR, selector)
                    if el and el.text:
                        product_info["name"] = el.text
                        break
                except:
                    continue
            
            # 가격 추출 시도
            price_selectors = [
                "span._1LY7D",
                "[class*='ProductPrice']",
                "[class*='price']",
            ]
            
            for selector in price_selectors:
                try:
                    el = driver.find_element(By.CSS_SELECTOR, selector)
                    if el and el.text:
                        price_text = re.sub(r'[^\d]', '', el.text)
                        if price_text:
                            product_info["price"] = int(price_text)
                            break
                except:
                    continue
            
            if product_info:
                return product_info
                
        except Exception as e:
            print(f"[!] DOM 추출 실패: {e}")
        
        # HTML 저장
        with open("page_source.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("[*] HTML 저장: page_source.html")
        
        return {"html": html[:5000]}
        
    except Exception as e:
        print(f"[ERROR] {e}")
        return None
        
    finally:
        if driver:
            driver.quit()
            print("[*] 브라우저 종료")


def main():
    url = "https://m.smartstore.naver.com/dyllispick/products/7454505963"
    
    print("=" * 60)
    print(" 네이버 스마트스토어 크롤러 (undetected-chromedriver)")
    print("=" * 60)
    print()
    
    result = get_product_info(url)
    
    if result:
        print()
        print("=" * 60)
        print(" 결과")
        print("=" * 60)
        
        if "html" in result and len(result) == 1:
            print("[*] HTML만 수집됨 (상품 정보 파싱 실패)")
            print(result["html"][:1000])
        else:
            # API 호출에 필요한 핵심 값
            print("=" * 40)
            print(" [API용 핵심 값]")
            print("=" * 40)
            print(f"payReferenceKey: {result.get('payReferenceKey', 'N/A')}")
            print(f"productNo: {result.get('productNo', 'N/A')}")
            print()
            
            # 상품 정보
            print("=" * 40)
            print(" [상품 정보]")
            print("=" * 40)
            print(f"상품명: {result.get('name', 'N/A')}")
            
            price = result.get('price', 0)
            if isinstance(price, int):
                print(f"가격: {price:,}원")
            else:
                print(f"가격: {price}")
                
            original = result.get('original_price', 0)
            if isinstance(original, int) and original > 0:
                print(f"원가: {original:,}원")
                
            print(f"할인율: {result.get('discount_rate', 0)}%")
            print(f"판매자: {result.get('seller', 'N/A')}")
            print(f"channelNo: {result.get('channelNo', 'N/A')}")
            print(f"리뷰 수: {result.get('review_count', 0)}")
            print(f"평점: {result.get('rating', 0)}")
            print(f"이미지: {len(result.get('images', []))}개")
            
            # 리뷰 API 호출
            pay_key = result.get('payReferenceKey')
            prod_no = result.get('productNo')
            
            if pay_key and prod_no:
                print()
                print("=" * 60)
                print(" 리뷰 수집")
                print("=" * 60)
                
                # 첫 페이지 리뷰 가져오기
                review_result = fetch_reviews(pay_key, prod_no, page=1, page_size=20)
                
                if review_result:
                    total_count = review_result.get("totalElements", 0)
                    total_pages = review_result.get("totalPages", 0)
                    reviews = review_result.get("contents", [])
                    is_first = review_result.get("first", False)
                    is_last = review_result.get("last", False)
                    
                    print(f"[*] 총 리뷰 수: {total_count}")
                    print(f"[*] 총 페이지 수: {total_pages}")
                    print(f"[*] 현재 페이지 리뷰: {len(reviews)}개")
                    print(f"[*] 첫 페이지: {is_first} / 마지막 페이지: {is_last}")
                    print()
                    
                    # 리뷰 샘플 출력
                    print("=" * 40)
                    print(" [리뷰 샘플 (최대 3개)]")
                    print("=" * 40)
                    
                    for i, review in enumerate(reviews[:3]):
                        print(f"\n--- 리뷰 {i+1} ---")
                        print(f"리뷰ID: {review.get('id', 'N/A')}")
                        print(f"작성자: {review.get('maskedWriterId', 'N/A')}")
                        print(f"평점: {review.get('reviewScore', 'N/A')}점")
                        print(f"리뷰타입: {review.get('reviewType', 'N/A')}")
                        print(f"컨텐츠타입: {review.get('reviewContentClassType', 'N/A')}")
                        print(f"작성일: {review.get('createDate', 'N/A')}")
                        print(f"도움수: {review.get('helpCount', 0)}")
                        print(f"옵션: {review.get('productOptionContent', 'N/A')}")
                        
                        # 첨부파일
                        attaches = review.get('reviewAttaches', [])
                        if attaches:
                            print(f"첨부파일: {len(attaches)}개")
                            for att in attaches[:2]:
                                att_type = att.get('reviewAttachmentType', '')
                                type_name = "이미지" if att_type == "I" else "동영상" if att_type == "M" else att_type
                                print(f"  - [{type_name}] {att.get('attachUrl', '')[:60]}...")
                        
                        # 리뷰 내용
                        content = review.get('reviewContent', '')
                        if len(content) > 150:
                            content = content[:150] + "..."
                        print(f"내용: {content}")
                    
                    # 리뷰 CSV 저장
                    save_reviews_to_csv(reviews, "reviews.csv")
            
    else:
        print("[!] 상품 정보를 가져오지 못했습니다.")


if __name__ == "__main__":
    main()
