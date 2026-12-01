/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.config;

import com.jstevenperry.sportsnet.framework.config.AbstractSportsnetProperties;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SportsnetProperties extends AbstractSportsnetProperties {

    // NFL properties
    @Value("${sportsnet.nfl.uri}")
    private String sportsnetNflUri;

    public String getSportsnetNflUri() {
        return sportsnetNflUri;
    }
}
