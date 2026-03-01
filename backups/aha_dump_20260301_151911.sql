PRAGMA foreign_keys=OFF;
BEGIN TRANSACTION;
CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        , name TEXT, phone TEXT, staff_can_invoice INTEGER DEFAULT 0, staff_can_view_today INTEGER DEFAULT 1);
INSERT INTO users VALUES(1,'admin@ahashine.local','01f3050dd37a11b1e87b265900307bb1$609b6d763e9cd7764427ea9406288c079382cfd7f6d52eb924641195f589ca6c','admin','2026-02-26T07:36:42.679557',NULL,'admin',0,1);
INSERT INTO users VALUES(2,'covandieuhanh@gmail.com','62183924a1b2adde4eb75ac0cf802caf$c0d74015a1088e5cb70c3b3dd83d5e997909328afe95542d0af1b7f01390bea5','user','2026-02-26T17:00:59.050597',NULL,NULL,0,1);
INSERT INTO users VALUES(3,'12@gmail.com','297e27c61d492226b046a20dc4bf8409$58679a47b440a55a30f333c1e3ae9988d54806d387928b644801ce7b61105442','staff','2026-02-26T18:00:03.791359','Khánh','000000099',1,0);
INSERT INTO users VALUES(29,'guest_0868877686_4c3cec5c@ahashine.local','9a3a9db911da5e0ecce8390e111a8612$f687bce47b857540b4488f5a320d197488b6e9575be0f6a74e9922085ee285c0','guest','2026-02-27T15:17:41.392916','Cường','0868877686',0,1);
INSERT INTO users VALUES(30,'user_0868877686_0afc3c3a@ahashine.local','978d99f03c04b7c3d07185c7d5a3f63e$c0ec3e5dcfd205d76c2203b6ea9cd28bd3ae7fa9a54be1fee2bcb508dffde167','user','2026-02-27T15:18:05.418997','Cường','0868877686',0,1);
INSERT INTO users VALUES(35,'guest_003242_f40d76eb@ahashine.local','758aecbc4a25d3c6935cfedb866b48c2$024d92907c54464c3bc86491d5e82228244b616e813c72cc7e26a964bd97123f','guest','2026-02-28T06:55:52.700884','Cường','003242',0,1);
CREATE TABLE services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            duration_minutes INTEGER NOT NULL DEFAULT 60
        , price REAL NOT NULL DEFAULT 0, thumbnail TEXT, gallery TEXT);
INSERT INTO services VALUES(5,'Gội đầu – Gội đầu gói phễu','Làm sạch da đầu kết hợp massage thư giãn nhẹ, giúp giảm căng thẳng.',60,210000.0,'https://images.pexels.com/photos/7755473/pexels-photo-7755473.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?hair,spa,shampoo", "https://source.unsplash.com/1280x720/?scalp,massage,spa"]');
INSERT INTO services VALUES(6,'Gội đầu – Gội sạch','Gội đầu làm sạch sâu, chăm sóc tóc và da đầu theo liệu trình tiêu chuẩn.',45,140000.0,'https://images.pexels.com/photos/23349908/pexels-photo-23349908.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?hair,spa,shampoo", "https://source.unsplash.com/1280x720/?scalp,massage,spa"]');
INSERT INTO services VALUES(7,'Gội đầu thư giãn','Liệu trình gội đầu nâng cao kết hợp massage thư giãn chuyên sâu.',75,320000.0,'https://images.pexels.com/photos/23349902/pexels-photo-23349902.jpeg?auto=compress&cs=tinysrgb&w=1200','["[\"https://source.unsplash.com/1280x720/?hair", "spa", "shampoo\"", "\"https://source.unsplash.com/1280x720/?scalp", "massage"]');
INSERT INTO services VALUES(8,'Diện chẩn – cổ vai gáy','Tác động huyệt đạo vùng mặt giúp hỗ trợ giảm đau và cân bằng cơ thể.',60,250000.0,'https://images.pexels.com/photos/14187889/pexels-photo-14187889.jpeg?auto=compress&cs=tinysrgb&w=1200','["[\"https://source.unsplash.com/1280x720/?acupressure", "therapy", "face\"", "\"https://source.unsplash.com/1280x720/?wellness", "healing"]');
INSERT INTO services VALUES(9,'Diện chẩn – CVG + lưng','Diện chẩn kết hợp vùng lưng, hỗ trợ lưu thông khí huyết.',75,350000.0,'https://images.pexels.com/photos/4599403/pexels-photo-4599403.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acupressure,therapy,face", "https://source.unsplash.com/1280x720/?wellness,healing,therapy"]');
INSERT INTO services VALUES(10,'Diện chẩn – Full body','Liệu trình diện chẩn toàn thân giúp thư giãn sâu và phục hồi năng lượng.',90,500000.0,'https://images.pexels.com/photos/6629562/pexels-photo-6629562.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acupressure,therapy,face", "https://source.unsplash.com/1280x720/?wellness,healing,therapy"]');
INSERT INTO services VALUES(11,'Diện chẩn – Mặt chuyên sâu','Tác động chuyên sâu vùng mặt hỗ trợ nâng cơ và cải thiện tuần hoàn.',60,250000.0,'https://images.pexels.com/photos/6663578/pexels-photo-6663578.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acupressure,therapy,face", "https://source.unsplash.com/1280x720/?wellness,healing,therapy"]');
INSERT INTO services VALUES(12,'Máy Olylife – Xoang sàn / đa xoang','Hỗ trợ làm thông xoang và cải thiện hô hấp.',60,400000.0,'https://images.pexels.com/photos/7216285/pexels-photo-7216285.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(13,'Máy Olylife – Vai cổ gáy cơ bản','Hỗ trợ giảm đau mỏi vai cổ gáy mức độ nhẹ đến trung bình.',60,250000.0,'https://images.pexels.com/photos/3764568/pexels-photo-3764568.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(14,'Máy Olylife – Vai cổ gáy chuyên sâu','Tác động chuyên sâu giúp giảm đau mỏi kéo dài vùng vai cổ gáy.',75,350000.0,'https://images.pexels.com/photos/6629550/pexels-photo-6629550.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(15,'Máy Olylife – Giãn tĩnh mạch','Hỗ trợ cải thiện lưu thông máu và tình trạng giãn tĩnh mạch.',75,500000.0,'https://images.pexels.com/photos/5793886/pexels-photo-5793886.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(16,'Máy Olylife – Nâng chỉnh cơ mặt trẻ hóa da','Kích thích cơ mặt giúp săn chắc và cải thiện độ đàn hồi da.',90,950000.0,'https://images.pexels.com/photos/7216286/pexels-photo-7216286.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(17,'Máy Olylife – Thải độc hàn khí','Hỗ trợ đào thải độc tố và cân bằng cơ thể.',60,300000.0,'https://images.pexels.com/photos/3760270/pexels-photo-3760270.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(18,'Máy Olylife – Đau đầu mất ngủ','Hỗ trợ giảm đau đầu và cải thiện chất lượng giấc ngủ.',60,300000.0,'https://images.pexels.com/photos/6629554/pexels-photo-6629554.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(19,'Máy Olylife – Gout','Hỗ trợ giảm đau và cải thiện triệu chứng liên quan đến gout.',60,300000.0,'https://images.pexels.com/photos/19695973/pexels-photo-19695973.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(20,'Máy Olylife – Phục hồi sinh lý nam nữ','Hỗ trợ tăng cường sinh lý và cân bằng nội tiết.',90,500000.0,'https://images.pexels.com/photos/5042610/pexels-photo-5042610.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(21,'Máy Olylife – Tiểu đường','Hỗ trợ cải thiện tuần hoàn và cân bằng cơ thể.',90,500000.0,'https://images.pexels.com/photos/7789612/pexels-photo-7789612.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?wellness,machine,therapy", "https://source.unsplash.com/1280x720/?electrotherapy,clinic"]');
INSERT INTO services VALUES(22,'Siết eo – Tiêu chuẩn','Hỗ trợ giảm mỡ vùng bụng và định hình vòng eo.',90,700000.0,'https://images.pexels.com/photos/7772651/pexels-photo-7772651.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?body,slimming,spa", "https://source.unsplash.com/1280x720/?waist,contouring,spa"]');
INSERT INTO services VALUES(23,'Da mụn dậy thì – Cơ bản','Làm sạch và xử lý mụn nhẹ cho da tuổi dậy thì.',60,250000.0,'https://images.pexels.com/photos/10600175/pexels-photo-10600175.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(24,'Da mụn dậy thì – Chuyên sâu','Điều trị mụn chuyên sâu kết hợp phục hồi da.',90,850000.0,'https://images.pexels.com/photos/25642679/pexels-photo-25642679.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(25,'Da mụn dậy thì – Điều trị','Phác đồ điều trị mụn toàn diện theo tình trạng da.',120,1600000.0,'https://images.pexels.com/photos/29648626/pexels-photo-29648626.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(26,'Da mụn thâm / viêm – Cơ bản','Làm sạch da và xử lý mụn viêm mức độ nhẹ.',60,250000.0,'https://images.pexels.com/photos/13899862/pexels-photo-13899862.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(27,'Da mụn thâm / viêm – Chuyên sâu','Điều trị mụn viêm và giảm thâm chuyên sâu.',90,850000.0,'https://images.pexels.com/photos/11816689/pexels-photo-11816689.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(28,'Da mụn thâm / viêm – Điều trị','Phác đồ điều trị chuyên sâu cho mụn viêm và thâm nặng.',120,2800000.0,'https://images.pexels.com/photos/30809949/pexels-photo-30809949.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(29,'Da mụn nhiễm Corticoid – Cơ bản','Làm sạch và phục hồi da tổn thương mức độ nhẹ.',60,250000.0,'https://images.pexels.com/photos/6977503/pexels-photo-6977503.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(30,'Da mụn nhiễm Corticoid – Chuyên sâu','Phục hồi da yếu và tổn thương do corticoid.',90,850000.0,'https://images.pexels.com/photos/6977468/pexels-photo-6977468.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(31,'Da mụn nhiễm Corticoid – Điều trị','Phác đồ phục hồi và tái tạo da chuyên sâu.',120,3000000.0,'https://images.pexels.com/photos/6977721/pexels-photo-6977721.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?acne,facial,clinic", "https://source.unsplash.com/1280x720/?skin,care,treatment"]');
INSERT INTO services VALUES(32,'Nám – Cơ bản','Hỗ trợ cải thiện nám nhẹ và làm sáng da.',60,250000.0,'https://images.pexels.com/photos/5938433/pexels-photo-5938433.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(33,'Nám – Chuyên sâu','Điều trị nám chuyên sâu kết hợp phục hồi da.',90,700000.0,'https://images.pexels.com/photos/5938439/pexels-photo-5938439.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(34,'Nám – Điều trị','Phác đồ điều trị nám toàn diện theo tình trạng da.',120,2000000.0,'https://images.pexels.com/photos/10600181/pexels-photo-10600181.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(35,'Nám – Nám mảng','Liệu trình chuyên biệt cho nám mảng diện rộng.',120,5500000.0,'https://images.pexels.com/photos/7161659/pexels-photo-7161659.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(36,'Nám – Nám nắng','Điều trị chuyên sâu cho nám do tác động ánh nắng.',120,3500000.0,'https://images.pexels.com/photos/32078962/pexels-photo-32078962.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(37,'Nám – Nám hỗn hợp','Phác đồ điều trị kết hợp nhiều loại nám.',120,7000000.0,'https://images.pexels.com/photos/9775292/pexels-photo-9775292.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(38,'Nám – Bớt Hori','Điều trị chuyên biệt cho bớt Hori và tăng sắc tố sâu.',120,5500000.0,'https://images.pexels.com/photos/7446686/pexels-photo-7446686.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,brightening,facial", "https://source.unsplash.com/1280x720/?pigmentation,facial,clinic"]');
INSERT INTO services VALUES(39,'Sẹo – Mặt','Điều trị sẹo mặt giúp cải thiện bề mặt và cấu trúc da.',120,4000000.0,'https://images.pexels.com/photos/4586727/pexels-photo-4586727.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?skin,scar,treatment", "https://source.unsplash.com/1280x720/?dermatology,facial,clinic"]');
INSERT INTO services VALUES(40,'Meso – Cơ bản','Liệu trình meso dưỡng da và cải thiện độ ẩm.',90,3000000.0,'https://images.pexels.com/photos/7446680/pexels-photo-7446680.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?mesotherapy,facial,clinic", "https://source.unsplash.com/1280x720/?antiaging,facial,treatment"]');
INSERT INTO services VALUES(41,'Meso – Chuyên sâu','Meso chuyên sâu tái tạo và trẻ hóa làn da.',120,8000000.0,'https://images.pexels.com/photos/7446690/pexels-photo-7446690.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?mesotherapy,facial,clinic", "https://source.unsplash.com/1280x720/?antiaging,facial,treatment"]');
INSERT INTO services VALUES(42,'Peel – Cơ bản','Peel da nhẹ giúp làm sáng và tái tạo bề mặt da.',60,2000000.0,'https://images.pexels.com/photos/5659012/pexels-photo-5659012.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?chemical,peel,facial", "https://source.unsplash.com/1280x720/?exfoliation,skin,clinic"]');
INSERT INTO services VALUES(43,'Peel – Chuyên sâu','Peel chuyên sâu hỗ trợ cải thiện sắc tố và kết cấu da.',90,2500000.0,'https://images.pexels.com/photos/5659020/pexels-photo-5659020.jpeg?auto=compress&cs=tinysrgb&w=1200','["https://source.unsplash.com/1280x720/?chemical,peel,facial", "https://source.unsplash.com/1280x720/?exfoliation,skin,clinic"]');
INSERT INTO services VALUES(44,'Dịch vụ lưu trữ (không còn bán)','Dịch vụ dùng để lưu lịch sử các lịch đặt cũ đã phát sinh trước khi cập nhật danh mục.',60,0.0,'https://source.unsplash.com/1280x720/?spa,archive,wellness','["https://source.unsplash.com/1280x720/?spa,archive,wellness"]');
CREATE TABLE bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            start_at TEXT NOT NULL,
            end_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            note TEXT,
            created_at TEXT NOT NULL, customer_name TEXT, customer_phone TEXT, customer_email TEXT, assigned_staff_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (service_id) REFERENCES services(id)
        );
INSERT INTO bookings VALUES(1,2,44,'2026-02-28T13:30:00','2026-02-28T15:00:00','rejected','','2026-02-26T17:01:29.563744',NULL,NULL,NULL,NULL);
INSERT INTO bookings VALUES(2,2,44,'2026-02-28T13:30:00','2026-02-28T14:10:00','completed','','2026-02-26T17:11:54.857727',NULL,NULL,NULL,3);
INSERT INTO bookings VALUES(19,30,44,'2026-02-28T10:20:00','2026-02-28T11:20:00','pending','','2026-02-27T15:17:41.395041','Cường','0868877686',NULL,NULL);
INSERT INTO bookings VALUES(22,35,8,'2026-02-28T15:00:00','2026-02-28T16:00:00','accepted','','2026-02-28T06:55:52.703336','Cường','003242',NULL,NULL);
CREATE TABLE sessions (
            sid TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
INSERT INTO sessions VALUES('027332d6ac0abf3eea232203100350ac0ac029b16b72857a',1,'2026-03-01T06:32:41.502726');
INSERT INTO sessions VALUES('01118e95b914107b4b066993841e1b90030446a7ba0f1a33',1,'2026-03-01T06:34:47.207367');
INSERT INTO sessions VALUES('03758d084076da5994cca25264fe90f1207bf47909608a9f',1,'2026-03-01T06:38:40.507811');
INSERT INTO sessions VALUES('e865f7c1a16b9a15d90695577cfa578c383a5d5a35877128',1,'2026-03-01T14:52:54.265479');
INSERT INTO sessions VALUES('8479106798fb36904530faf91926624283215c989884afc0',1,'2026-03-01T14:53:39.505986');
INSERT INTO sessions VALUES('c7b958ae30ea0cfa4f0961606576e217e7b285131a22bd32',1,'2026-03-01T14:55:25.196818');
INSERT INTO sessions VALUES('6f16964d916292ea0f84955f62857d34059b34a2906fe4a5',1,'2026-03-01T15:14:36.469889');
INSERT INTO sessions VALUES('38e89fac3ba2470018239c3ad6c918b7ab76111b19bab568',1,'2026-03-01T15:15:11.353054');
INSERT INTO sessions VALUES('782a995871ecd3a56e1378cab9d81ee5e95ddb585199957d',1,'2026-03-01T15:16:04.800719');
INSERT INTO sessions VALUES('e3d6abe17c9aebd5bc86d7ea2cce0f2fde6bb677fac9a382',1,'2026-03-01T15:48:59.900726');
INSERT INTO sessions VALUES('11641a7968aa81ee1d37bcf342444a09d68ef20a97641c5d',1,'2026-03-02T06:33:14.479521');
INSERT INTO sessions VALUES('e979080156316bd9ca75e2cf663509baeb95112017d0718d',1,'2026-03-02T06:44:08.325426');
INSERT INTO sessions VALUES('e3e00b97f0c3006ef37a092c55e47da0824d01752e398c7d',1,'2026-03-02T06:51:36.199809');
INSERT INTO sessions VALUES('eb869619858741b074885afb65093f92a9aebade08a5b82f',1,'2026-03-02T06:55:56.839479');
INSERT INTO sessions VALUES('36e231084cd5501b0661a920b3ebd2e51102758e2214d799',1,'2026-03-02T07:04:09.700925');
INSERT INTO sessions VALUES('3ca2a9ff210c43c6ffd954c697f3d035e2989438f713b550',1,'2026-03-02T07:05:05.616956');
INSERT INTO sessions VALUES('5bc18345f4096f5685e68a32f8fe54f6e31ed98241ceb84a',1,'2026-03-02T07:21:59.135370');
INSERT INTO sessions VALUES('82325af92df0cedb2cc8baed2f588612de32cb602e6c6728',1,'2026-03-02T07:32:31.537103');
INSERT INTO sessions VALUES('1b0a2114e92bea82941666cfcd7212f54c23d21797e9e367',1,'2026-03-02T07:38:27.541584');
INSERT INTO sessions VALUES('be2f72d9fe7e9ed71419f64c13afce0681309807e4e6ce6e',1,'2026-03-02T07:44:16.040881');
CREATE TABLE notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
INSERT INTO notifications VALUES(1,2,'Lịch Massage body đá nóng lúc 2026-02-28T13:30:00 bị từ chối.','2026-02-26T17:58:46.998539');
INSERT INTO notifications VALUES(2,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã được duyệt.','2026-02-26T17:58:49.549304');
INSERT INTO notifications VALUES(3,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã được duyệt.','2026-02-26T17:58:51.015597');
INSERT INTO notifications VALUES(4,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã hoàn thành.','2026-02-26T17:59:11.244086');
INSERT INTO notifications VALUES(9,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã được duyệt.','2026-02-27T06:38:47.835959');
INSERT INTO notifications VALUES(10,3,'Bạn được cập nhật lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 (đã được duyệt).','2026-02-27T06:38:47.837160');
INSERT INTO notifications VALUES(11,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã hoàn thành.','2026-02-27T06:38:50.320843');
INSERT INTO notifications VALUES(12,3,'Bạn được cập nhật lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 (đã hoàn thành).','2026-02-27T06:38:50.322138');
INSERT INTO notifications VALUES(13,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã được duyệt.','2026-02-27T06:38:51.953185');
INSERT INTO notifications VALUES(14,3,'Bạn được cập nhật lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 (đã được duyệt).','2026-02-27T06:38:51.954422');
INSERT INTO notifications VALUES(15,2,'Lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 đã hoàn thành.','2026-02-27T06:38:52.947428');
INSERT INTO notifications VALUES(16,3,'Bạn được cập nhật lịch Triệt lông công nghệ cao lúc 2026-02-28T13:30:00 (đã hoàn thành).','2026-02-27T06:38:52.948614');
INSERT INTO notifications VALUES(38,35,'Lịch Diện chẩn – cổ vai gáy lúc 2026-02-28T15:00:00 đã được cập nhật thành duyệt.','2026-02-28T07:17:31.657549');
CREATE TABLE attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            staff_id INTEGER NOT NULL,
            status TEXT NOT NULL, -- checkin/checkout
            ts TEXT NOT NULL, note TEXT,
            FOREIGN KEY (staff_id) REFERENCES users(id)
        );
INSERT INTO attendance VALUES(1,3,'checkin','2026-02-26T18:00:36.040670',NULL);
INSERT INTO attendance VALUES(2,3,'checkout','2026-02-26T18:00:39.862654',NULL);
INSERT INTO attendance VALUES(3,3,'checkout','2026-02-26T18:00:41.550637',NULL);
INSERT INTO attendance VALUES(4,3,'checkin','2026-02-26T18:00:43.116001',NULL);
INSERT INTO attendance VALUES(5,3,'checkout','2026-02-27T06:38:30.154927',NULL);
INSERT INTO attendance VALUES(6,3,'checkout','2026-02-27T06:38:31.521860',NULL);
CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_user_id INTEGER NOT NULL,
            to_user_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (from_user_id) REFERENCES users(id),
            FOREIGN KEY (to_user_id) REFERENCES users(id)
        );
CREATE TABLE invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            staff_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (staff_id) REFERENCES users(id)
        );
INSERT INTO sqlite_sequence VALUES('users',35);
INSERT INTO sqlite_sequence VALUES('services',44);
INSERT INTO sqlite_sequence VALUES('bookings',22);
INSERT INTO sqlite_sequence VALUES('notifications',38);
INSERT INTO sqlite_sequence VALUES('attendance',6);
INSERT INTO sqlite_sequence VALUES('invoices',7);
COMMIT;
